"""Produce a structural profile of the verified Olist CSVs."""

import csv
import json
import tempfile
from pathlib import Path

from src.ingestion.acquire_olist import FILES, MANIFEST, verify


def profile_csv(path: Path) -> dict:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        columns = next(reader, [])
        if not columns or any(not name for name in columns) or len(set(columns)) != len(columns):
            raise ValueError(f"Cabeçalho ausente ou inválido: {path.name}")
        null_counts = dict.fromkeys(columns, 0)
        row_count = 0
        for row in reader:
            if len(row) != len(columns):
                raise ValueError(
                    f"{path.name}: número de campos inválido na linha {reader.line_num}."
                )
            row_count += 1
            for column, value in zip(columns, row, strict=True):
                if value == "":
                    null_counts[column] += 1
    return {"columns": columns, "row_count": row_count, "empty_fields": null_counts}


def profile_raw(raw: Path) -> dict:
    verify(raw)
    manifest = json.loads((raw / MANIFEST).read_text(encoding="utf-8"))
    checksums = {file["name"]: file["sha256"] for file in manifest["files"]}
    tables = {name: {"sha256": checksums[name], **profile_csv(raw / name)} for name in FILES}
    verify(raw)
    return {"dataset": manifest["dataset"], "version": manifest["version"], "tables": tables}


if __name__ == "__main__":
    data = Path(__file__).resolve().parents[2] / "data"
    result = profile_raw(data / "raw")
    output = data / "processed" / "olist-raw-profile.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".profile-", dir=output.parent) as temporary:
        candidate = Path(temporary) / output.name
        candidate.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        candidate.replace(output)
    print(output.relative_to(data.parent))
