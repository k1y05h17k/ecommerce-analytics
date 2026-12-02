"""Write Parquet and verify its typed round trip before publication."""

import hashlib
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_parquet(path: Path, table: pa.Table) -> dict:
    # Parquet stores seconds as milliseconds. Normalize explicitly before comparison.
    schema = pa.schema(
        [
            field.with_type(pa.timestamp("ms")) if field.type == pa.timestamp("s") else field
            for field in table.schema
        ]
    )
    normalized = table.cast(schema)
    pq.write_table(normalized, path, compression="zstd")
    restored = pq.read_table(path)
    if not restored.schema.equals(schema) or not restored.equals(normalized):
        raise ValueError(
            f"{path.name}: divergência de schema, contagem ou conteúdo após reler Parquet."
        )
    return {
        "rows": len(normalized),
        "size_bytes": path.stat().st_size,
        "sha256": sha256(path),
        "schema": [
            {"name": field.name, "type": str(field.type), "nullable": field.nullable}
            for field in schema
        ],
    }
