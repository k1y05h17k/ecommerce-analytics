import subprocess
from unittest.mock import Mock

import pytest

from src.ingestion.acquire_olist import DATASET, FILES, MANIFEST, acquire


@pytest.fixture
def distribution(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    (root / ".gitignore").write_text("data/\n")
    source = tmp_path / "download"
    source.mkdir()
    for name in FILES:
        (source / name).write_text("id,value\r\n1,original\r\n")
    return root, source


def test_acquires_pinned_version_and_reuses_verified_raw(distribution):
    root, source = distribution
    download = Mock(return_value=source)
    raw = root / "data/raw"
    raw.mkdir(parents=True)
    existing = raw / FILES[0]
    existing.write_bytes((source / FILES[0]).read_bytes())
    original_inode = existing.stat().st_ino

    acquire(root, download)
    manifest = (raw / MANIFEST).read_bytes()
    acquire(root, download)

    download.assert_called_once_with(f"{DATASET}/versions/2")
    assert existing.stat().st_ino == original_inode
    assert (raw / MANIFEST).read_bytes() == manifest
    assert all((raw / name).read_bytes() == (source / name).read_bytes() for name in FILES)


def test_rejects_incomplete_download(distribution):
    root, source = distribution
    (source / FILES[0]).unlink()
    with pytest.raises(ValueError, match="CSV ausentes"):
        acquire(root, Mock(return_value=source))
    assert not (root / "data/raw").exists()


@pytest.mark.parametrize("remove", [False, True])
def test_rejects_damaged_raw_without_downloading(distribution, remove):
    root, source = distribution
    download = Mock(return_value=source)
    acquire(root, download)
    path = root / "data/raw" / FILES[0]
    if remove:
        path.unlink()
    else:
        path.write_text("damaged")
    with pytest.raises(ValueError, match="CSV ausentes|SHA-256 divergente"):
        acquire(root, download)
    download.assert_called_once()
