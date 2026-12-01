import os
import runpy
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from infrastructure.smoke import check_stack


def test_synthetic_stack():
    check_stack()


def test_app_empty_state():
    entrypoint = Path(__file__).resolve().parents[1] / "app" / "main.py"
    app = AppTest.from_file(str(entrypoint)).run()
    assert not app.exception
    assert app.title[0].value == "E-Commerce Analytics"
    assert app.info[0].value == "Nenhum conjunto de dados carregado."


def test_lab_requires_valid_argon2id(monkeypatch):
    argon2 = pytest.importorskip("argon2")
    config_class = pytest.importorskip("traitlets.config").Config
    path = Path(__file__).resolve().parents[1] / "infrastructure" / "jupyter_config.py"
    hasher = argon2.PasswordHasher()
    valid = "argon2:" + hasher.hash("synthetic-password")
    monkeypatch.delenv("JUPYTER_PASSWORD_HASH", raising=False)

    invalid_values = (None, "argon2:$argon2id$malformed", valid.replace("argon2id", "argon2i", 1))
    for value in invalid_values:
        if value is not None:
            monkeypatch.setenv("JUPYTER_PASSWORD_HASH", value)
        with pytest.raises(SystemExit, match="Argon2id válido"):
            runpy.run_path(str(path))

    config = config_class()
    monkeypatch.setenv("JUPYTER_PASSWORD_HASH", valid)
    runpy.run_path(str(path), init_globals={"get_config": lambda: config})
    assert "JUPYTER_PASSWORD_HASH" not in os.environ
    assert config.PasswordIdentityProvider.hashed_password == valid
    assert config.PasswordIdentityProvider.password_required is True
    assert config.IdentityProvider.token == ""
