"""Compose Raw validation, Processed persistence and Analytics publication."""

import fcntl
import json
import logging
import tempfile
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import pandas as pd
import pyarrow.compute as pc
import pyarrow.parquet as pq

from src.analytics.olist_tables import build_analytics
from src.ingestion.acquire_olist import MANIFEST as RAW_MANIFEST
from src.ingestion.acquire_olist import verify
from src.ingestion.olist_csv import read_csv
from src.transformation.olist_parquet import sha256, write_parquet
from src.validation.olist_quality import assess, finding
from src.validation.olist_schema import CONTRACTS, source_name, validate_schema

LOGGER = logging.getLogger(__name__)
ETL_MANIFEST = "etl-manifest.json"
ANALYTICS_INPUTS = {
    "orders_analytics": ["orders", "customers", "order_reviews"],
    "order_items_analytics": ["order_items", "products", "category_translation", "sellers"],
}


def read_inventory(raw: Path) -> dict:
    verify(raw)
    return json.loads((raw / RAW_MANIFEST).read_text(encoding="utf-8"))


def log_stage(
    stage: str,
    name: str,
    started: float,
    count_in: int,
    count_out: int,
    warnings: int = 0,
    rejected: int = 0,
) -> None:
    LOGGER.info(
        "stage=%s dataset=%s input=%d output=%d rejected=%d alerts=%d elapsed_s=%.3f status=ok",
        stage,
        name,
        count_in,
        count_out,
        rejected,
        warnings,
        perf_counter() - started,
    )


def equivalent(data: Path, stage: Path, candidate: dict, current: dict) -> bool:
    if current.get("source") != candidate["source"] or current.get("schema_version") != 1:
        return False
    if current.get("quality", {}).get("sha256") != candidate["quality"]["sha256"]:
        return False
    quality = data / current["quality"]["path"]
    if not quality.is_file() or sha256(quality) != current["quality"]["sha256"]:
        return False
    for layer in ("processed", "analytics"):
        if current.get(layer, {}).keys() != candidate[layer].keys():
            return False
        for name, metadata in candidate[layer].items():
            prior = current[layer][name]
            path = data / prior["path"]
            if any(prior.get(key) != metadata[key] for key in ("rows", "schema", "inputs")):
                return False
            if not path.is_file() or sha256(path) != prior["sha256"]:
                return False
            if not pq.read_table(path).equals(pq.read_table(stage / layer / f"{name}.parquet")):
                return False
    return True


def run_etl(data: Path) -> dict:
    started = perf_counter()
    raw = data / "raw"
    source = read_inventory(raw)
    raw_sha = sha256(raw / RAW_MANIFEST)
    raw_files = {file["name"]: file for file in source["files"]}
    processed, analytics = data / "processed", data / "analytics"
    processed.mkdir(exist_ok=True)
    analytics.mkdir(exist_ok=True)
    manifest_path = processed / ETL_MANIFEST
    with (processed / ".etl.lock").open("a") as lock, tempfile.TemporaryDirectory(dir=data) as tmp:
        fcntl.flock(lock, fcntl.LOCK_EX)
        stage = Path(tmp)
        for layer in ("processed", "analytics"):
            (stage / layer).mkdir()
        generation = uuid4().hex
        manifest = {
            "schema_version": 1,
            "generation": generation,
            "source": {
                **{
                    key: source[key]
                    for key in ("dataset", "version", "source", "license", "attribution")
                },
                "manifest_sha256": raw_sha,
            },
            "processed": {},
            "analytics": {},
        }
        tables = {}
        for name in CONTRACTS:
            time = perf_counter()
            raw_table = read_csv(raw / source_name(name))
            typed = validate_schema(name, raw_table)
            tables[name] = typed
            log_stage("schema", name, time, len(raw_table), len(typed))
        time = perf_counter()
        frames = {
            name: table.to_pandas(types_mapper=pd.ArrowDtype) for name, table in tables.items()
        }
        quality = assess(frames)
        del frames
        row_count = sum(map(len, tables.values()))
        log_stage(
            "quality",
            "olist",
            time,
            row_count,
            row_count,
            sum(item["affected_rows"] > 0 for item in quality["findings"]),
        )
        for name, typed in tables.items():
            time = perf_counter()
            path = stage / "processed" / f"{name}.parquet"
            manifest["processed"][name] = {
                **write_parquet(path, typed),
                "path": f"processed/etl/{generation}/{path.name}",
                "inputs": [raw_files[source_name(name)]],
            }
            log_stage("processed", name, time, len(typed), len(typed))
        del tables
        joins: list[dict] = []
        time = perf_counter()
        analytics_tables = build_analytics(stage / "processed", joins)
        for name, table in analytics_tables.items():
            path = stage / "analytics" / f"{name}.parquet"
            manifest["analytics"][name] = {
                **write_parquet(path, table),
                "path": f"analytics/etl/{generation}/{path.name}",
                "inputs": ANALYTICS_INPUTS[name],
            }
            log_stage("analytics", name, time, len(table), len(table))
        orders = analytics_tables["orders_analytics"]
        items = analytics_tables["order_items_analytics"]
        quality["eligibility"] = {
            name: int(pc.sum(table[name]).as_py() or 0)
            for table, names in (
                (orders, ("logistics_eligible", "review_eligible")),
                (items, ("amount_eligible",)),
            )
            for name in names
        }
        quality["findings"].extend(
            [
                finding(
                    "order_items_analytics",
                    "product_category_name",
                    "missing_category",
                    items["product_category_name"].null_count,
                    len(items),
                    "MEDIUM",
                    "preservar sem categoria",
                    "O produto de origem não informa categoria.",
                    "A categoria ausente deve aparecer separadamente no recorte.",
                ),
                finding(
                    "order_items_analytics",
                    "product_category_name_english",
                    "missing_translation",
                    pc.sum(
                        pc.and_(
                            pc.is_valid(items["product_category_name"]),
                            pc.is_null(items["product_category_name_english"]),
                        )
                    ).as_py()
                    or 0,
                    len(items),
                    "MEDIUM",
                    "preservar categoria em português",
                    "Uma categoria presente na origem não consta na tradução.",
                    "A tradução não pode ser usada como filtro de inclusão.",
                ),
            ]
        )
        quality["joins"] = joins
        quality["source"] = manifest["source"]
        quality_path = stage / "processed" / "quality.json"
        quality_path.write_text(
            json.dumps(quality, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        manifest["quality"] = {
            "path": f"processed/etl/{generation}/quality.json",
            "sha256": sha256(quality_path),
        }
        if read_inventory(raw) != source or sha256(raw / RAW_MANIFEST) != raw_sha:
            raise ValueError("Manifesto Raw mudou durante o ETL.")
        if manifest_path.exists():
            current = json.loads(manifest_path.read_text(encoding="utf-8"))
            if equivalent(data, stage, manifest, current):
                LOGGER.info(
                    "stage=publish status=reused generation=%s elapsed_s=%.3f",
                    current["generation"],
                    perf_counter() - started,
                )
                return current

        # The manifest is the single publication point. Readers can keep using
        # its previous generation while both new directories are installed.
        for layer in ("processed", "analytics"):
            destination = data / layer / "etl"
            destination.mkdir(exist_ok=True)
            (stage / layer).rename(destination / generation)
        pending = stage / ETL_MANIFEST
        pending.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        pending.replace(manifest_path)
        LOGGER.info(
            "stage=publish status=published generation=%s elapsed_s=%.3f",
            generation,
            perf_counter() - started,
        )
    return manifest


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        run_etl(Path(__file__).resolve().parents[1] / "data")
    except (ValueError, OSError) as error:
        LOGGER.error("stage=etl status=error error=%s", error)
        raise SystemExit(1) from None
