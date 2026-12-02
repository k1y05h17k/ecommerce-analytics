"""Prepare and verify the pinned Olist Raw distribution."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

DATASET = "olistbr/brazilian-ecommerce"
VERSION = 2
SOURCE = "https://www.kaggle.com/olistbr/brazilian-ecommerce/home/"
METADATA = {
    "dataset": DATASET,
    "version": VERSION,
    "source": SOURCE,
    "license": "CC BY-NC-SA 4.0",
    "attribution": "Brazilian E-Commerce Public Dataset by Olist (Olist and collaborators)",
}
FILES = tuple(
    f"olist_{name}_dataset.csv"
    for name in (
        "customers",
        "geolocation",
        "order_items",
        "order_payments",
        "order_reviews",
        "orders",
        "products",
        "sellers",
    )
) + ("product_category_name_translation.csv",)
MANIFEST = "acquisition-manifest.json"


def inventory(directory):
    actual = {p.name for p in directory.iterdir() if p.suffix.lower() == ".csv"}
    if actual != set(FILES):
        raise ValueError(
            f"CSV ausentes: {sorted(set(FILES) - actual)}. Extras: {sorted(actual - set(FILES))}."
        )
    files = []
    for name in FILES:
        path = directory / name
        if path.is_symlink() or not path.is_file() or not path.stat().st_size:
            raise ValueError(f"CSV inválido: {path}")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
            size = os.fstat(stream.fileno()).st_size
        files.append({"name": name, "size_bytes": size, "sha256": digest})
    return files


def verify(raw):
    manifest_path = raw / MANIFEST
    if manifest_path.is_symlink():
        raise ValueError("Manifesto é um link simbólico.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if any(manifest.get(key) != value for key, value in METADATA.items()):
        raise ValueError("Metadados do manifesto divergentes.")
    if manifest.get("files") != inventory(raw):
        raise ValueError("Tamanho ou SHA-256 divergente no Raw.")
    if not datetime.fromisoformat(manifest["acquired_at"]).utcoffset() == UTC.utcoffset(None):
        raise ValueError("Data de aquisição deve estar em UTC.")


def acquire(root, download):
    raw = root / "data/raw"
    paths = [str(Path("data/raw") / name) for name in (*FILES, MANIFEST)]
    tracked = subprocess.check_output(["git", "ls-files", "--", "data/raw/"], cwd=root)
    ignored = subprocess.check_output(["git", "check-ignore", "--", *paths], cwd=root)
    if tracked or set(ignored.decode().splitlines()) != set(paths):
        raise ValueError("Git deve ignorar todos os CSVs e o manifesto.")
    if raw.is_symlink() or raw.parent.is_symlink():
        raise ValueError("Raw e seu diretório pai devem ser diretórios locais.")
    if os.path.lexists(raw / MANIFEST):
        verify(raw)
        return

    source = Path(download(f"{DATASET}/versions/{VERSION}"))
    expected = inventory(source)
    raw.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".olist-", dir=raw) as temporary:
        stage = Path(temporary)
        for name in FILES:
            shutil.copyfile(source / name, stage / name)
        if inventory(stage) != expected:
            raise ValueError("SHA-256 divergente durante a cópia.")

        records = {record["name"]: record for record in expected}
        for path in raw.iterdir():
            if path.suffix.lower() != ".csv":
                continue
            if path.name not in records or path.is_symlink() or not path.is_file():
                raise ValueError(f"CSV inesperado no Raw: {path}")
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if digest != records[path.name]["sha256"]:
                raise ValueError(f"CSV existente diverge da distribuição oficial: {path}")

        for name in FILES:
            if not (raw / name).exists():
                os.link(stage / name, raw / name)
        if inventory(raw) != expected:
            raise ValueError("SHA-256 divergente após disponibilizar o Raw.")
        manifest = {**METADATA, "acquired_at": datetime.now(UTC).isoformat(), "files": expected}
        (stage / MANIFEST).write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        os.link(stage / MANIFEST, raw / MANIFEST)
    verify(raw)


def download(handle, temporary):
    if version("kagglehub") != "1.0.3":
        raise ValueError("Use KaggleHub 1.0.3.")
    kaggle_dir = Path.home() / ".kaggle"
    if any(
        os.path.lexists(kaggle_dir / name)
        for name in ("access_token", "access_token.txt", "kaggle.json")
    ):
        raise ValueError(
            "Execute em uma conta Ubuntu dedicada, sem arquivos de credenciais Kaggle."
        )
    # Isolate Kaggle and netrc configuration before importing the client.
    for name in tuple(os.environ):
        if name.startswith(("KAGGLE", "COLAB")) or name == "TBE_RUNTIME_ADDR":
            del os.environ[name]
    os.environ["KAGGLE_CONFIG_DIR"] = temporary
    os.environ["KAGGLEHUB_CACHE"] = temporary
    os.environ["NETRC"] = str(Path(temporary) / "netrc")
    import kagglehub

    return kagglehub.dataset_download(handle)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="olist-kaggle-") as temporary:
        acquire(Path(__file__).resolve().parents[2], lambda handle: download(handle, temporary))
    print(
        "Olist v2: 9 CSVs verificados por SHA-256; manifesto em data/raw/acquisition-manifest.json."
    )
