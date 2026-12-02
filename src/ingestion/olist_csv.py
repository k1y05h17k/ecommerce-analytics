"""Read source CSVs as strings so schema conversion stays explicit."""

import csv
from pathlib import Path

import pyarrow as pa
from pyarrow import csv as arrow_csv


def read_csv(path: Path) -> pa.Table:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        try:
            header = next(csv.reader(stream, strict=True))
        except (StopIteration, csv.Error):
            raise ValueError(f"{path.name}: cabeçalho CSV inválido.") from None
    if not header or not all(header) or len(header) != len(set(header)):
        raise ValueError(f"{path.name}: cabeçalho vazio ou duplicado.")
    try:
        return arrow_csv.read_csv(
            path,
            parse_options=arrow_csv.ParseOptions(newlines_in_values=True, ignore_empty_lines=False),
            convert_options=arrow_csv.ConvertOptions(
                column_types=dict.fromkeys(header, pa.string()),
                null_values=[""],
                strings_can_be_null=True,
            ),
        )
    except (pa.ArrowInvalid, UnicodeError):
        raise ValueError(f"{path.name}: CSV inválido ou codificação incompatível.") from None
