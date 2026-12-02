import csv
import json
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src import olist_etl
from src.analytics.olist_tables import left_join
from src.ingestion.acquire_olist import MANIFEST, METADATA, inventory
from src.ingestion.olist_csv import read_csv
from src.transformation.olist_parquet import sha256
from src.validation.olist_quality import validate_keys
from src.validation.olist_schema import schema_for, source_name, validate_schema

PURCHASE = "2018-02-01 08:15:00"
DELIVERY = "2018-02-03 11:15:00"
ESTIMATE = "2018-02-03 00:00:00"
LATER = "2018-02-04 10:00:00"
CUSTOMER = "c" * 32
ORDER = "a" * 32
OTHER_ORDER = "b" * 32
PRODUCT = "d" * 32
SELLER = "e" * 32
ORPHAN = "f" * 32


def write_source(raw: Path, name: str, rows: list[tuple]) -> None:
    with (raw / source_name(name)).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(schema_for(name).names)
        writer.writerows(rows)


def seal(raw: Path) -> None:
    manifest = {**METADATA, "acquired_at": "2026-01-01T00:00:00+00:00", "files": inventory(raw)}
    (raw / MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")


@pytest.fixture
def data(tmp_path: Path) -> Path:
    raw = tmp_path / "raw"
    raw.mkdir()
    sources = {
        "customers": [
            (CUSTOMER, CUSTOMER, "01234", "cidade", "SP"),
            (OTHER_ORDER, CUSTOMER, "99999", "outra", "RJ"),
        ],
        "geolocation": [("01234", "-20.1", "-45.1", "cidade", "SP")] * 2,
        "orders": [
            (ORDER, CUSTOMER, "delivered", PURCHASE, PURCHASE, PURCHASE, DELIVERY, ESTIMATE),
            (OTHER_ORDER, OTHER_ORDER, "delivered", PURCHASE, None, None, None, ESTIMATE),
        ],
        "order_items": [
            (ORDER, 1, PRODUCT, SELLER, DELIVERY, "10.01", "2.10"),
            (ORDER, 2, PRODUCT, SELLER, DELIVERY, "20.02", "3.00"),
        ],
        "order_payments": [
            (ORDER, 1, "credit_card", 1, "30.03"),
            (ORPHAN, 1, "voucher", 0, "5.01"),
        ],
        "order_reviews": [
            (CUSTOMER, ORDER, 1, None, "multiline\ncomment", ESTIMATE, DELIVERY),
            (PRODUCT, ORDER, 4, None, None, ESTIMATE, LATER),
            (SELLER, ORDER, 6, None, None, ESTIMATE, LATER),
            (ORPHAN, ORDER, 2, None, None, LATER, DELIVERY),
        ],
        "products": [(PRODUCT, "categoria", "12.0", None, 0, None, 0, 0, 0)],
        "sellers": [(SELLER, "01234", "cidade", "SP")],
        "category_translation": [("categoria", "category")],
    }
    for name, rows in sources.items():
        write_source(raw, name, rows)
    seal(raw)
    return tmp_path


def test_missing_raw_file(data: Path) -> None:
    (data / "raw" / source_name("orders")).unlink()
    with pytest.raises(ValueError, match="CSV ausentes"):
        olist_etl.run_etl(data)
    assert not (data / "processed").exists()


def test_schema_rejects_missing_extra_and_duplicate_columns(data: Path) -> None:
    path = data / "raw" / source_name("sellers")
    raw = read_csv(path)
    with pytest.raises(ValueError, match="seller_city.*wrong"):
        validate_schema(
            "sellers",
            raw.rename_columns(["seller_id", "seller_zip_code_prefix", "wrong", "seller_state"]),
        )
    path.write_text("seller_id,seller_id\nA,B\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicado"):
        read_csv(path)


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("order_id", None, "nulos"),
        ("order_item_id", "1.5", "incompatíveis"),
        ("price", "12.001", "incompatíveis"),
        ("freight_value", "NaN", "incompatíveis"),
        ("shipping_limit_date", "2018-02-30 11:00:00", "conversão inválida"),
        ("shipping_limit_date", "0000-01-01 00:00:00", "incompatíveis"),
    ],
)
def test_rejects_invalid_types_and_required_nulls(
    data: Path,
    column: str,
    value: str | None,
    message: str,
) -> None:
    raw = read_csv(data / "raw" / source_name("order_items"))
    index = raw.column_names.index(column)
    raw = raw.set_column(index, column, pa.array([value] * len(raw), type=pa.string()))
    with pytest.raises(ValueError, match=message):
        validate_schema("order_items", raw)


def test_validates_primary_key_and_merge_contract() -> None:
    left = pd.DataFrame({"order_id": ["x", "x"]})
    with pytest.raises(ValueError, match="2 duplicados"):
        validate_keys("orders", left)
    with pytest.raises(ValueError, match="1 nulos"):
        validate_keys("orders", pd.DataFrame({"order_id": [None]}))
    with pytest.raises(pd.errors.MergeError):
        left_join(left, left, "order_id", "many_to_one", [], "items_orders")


def test_pipeline_quality_round_trip_and_idempotency(data: Path) -> None:
    before = {file.name: sha256(file) for file in (data / "raw").iterdir()}
    manifest = olist_etl.run_etl(data)
    report = json.loads((data / manifest["quality"]["path"]).read_text(encoding="utf-8"))
    assert len(manifest["processed"]) == 9
    for artifact in [*manifest["processed"].values(), *manifest["analytics"].values()]:
        path = data / artifact["path"]
        assert sha256(path) == artifact["sha256"]
        assert pq.ParquetFile(path).metadata.num_rows == artifact["rows"]
        assert pq.ParquetFile(path).metadata.row_group(0).column(0).compression == "ZSTD"
    orders = pq.read_table(data / manifest["analytics"]["orders_analytics"]["path"])
    items = pq.read_table(data / manifest["analytics"]["order_items_analytics"]["path"])
    assert len(orders) == len(items) == 2
    assert orders["review_score"].to_pylist() == [4, None]
    assert orders["logistics_eligible"].to_pylist() == [True, False]
    assert orders["customer_zip_code_prefix"].to_pylist() == ["01234", "99999"]
    assert orders["order_purchase_timestamp"].type == pa.timestamp("ms")
    assert items["price"].type == pa.decimal128(16, 2)
    assert items["price"].to_pylist() == [Decimal("10.01"), Decimal("20.02")]
    assert items["freight_value"].to_pylist() == [Decimal("2.10"), Decimal("3.00")]
    payments = next(check for check in report["relationships"] if check["left"] == "order_payments")
    assert payments["left_unmatched_rows"] == 1
    assert report["keys"]["customers"][1]["repeated_key_rows"] == 2
    assert report["keys"]["geolocation"][0]["repeated_key_rows"] == 2
    assert report["joins"][-1]["price"] == {"before": "30.03", "after": "30.03"}
    assert olist_etl.run_etl(data) == manifest
    assert list((data / "analytics/etl").iterdir()) == [
        data / "analytics/etl" / manifest["generation"],
    ]
    assert {file.name: sha256(file) for file in (data / "raw").iterdir()} == before


def test_failed_reexecution_preserves_published_generation(
    data: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = olist_etl.run_etl(data)
    path = data / "processed" / olist_etl.ETL_MANIFEST

    def fail(*args: object) -> None:
        raise OSError("fixture de falha de escrita")

    monkeypatch.setattr(olist_etl, "write_parquet", fail)
    with pytest.raises(OSError, match="fixture"):
        olist_etl.run_etl(data)
    assert json.loads(path.read_text(encoding="utf-8")) == first
    assert all((data / entry["path"]).is_file() for entry in first["processed"].values())
