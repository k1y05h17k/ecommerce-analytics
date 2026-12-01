"""Exercita a stack com uma tabela sintética em memória."""

import argparse
import os
import sys
from importlib.metadata import version
from io import BytesIO


def check_stack():
    import pandas as pd
    import plotly.express as px
    from streamlit.testing.v1 import AppTest

    original = pd.DataFrame({"pedido": [1, 2], "valor": [12, 23]})
    parquet = BytesIO()
    original.to_parquet(parquet, engine="pyarrow", index=False)
    parquet.seek(0)
    restored = pd.read_parquet(parquet, engine="pyarrow")
    pd.testing.assert_frame_equal(restored, original)

    figure = px.bar(restored, x="pedido", y="valor")
    if len(figure.data) != 1 or list(figure.data[0].y) != [12, 23]:
        raise RuntimeError("Plotly não preservou os valores da tabela.")

    app = AppTest.from_string('import streamlit as st\nst.write("Ambiente OK")').run()
    if len(app.exception) or [item.value for item in app.markdown] != ["Ambiente OK"]:
        raise RuntimeError("Streamlit não renderizou a aplicação de teste.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require-non-root", action="store_true")
    args = parser.parse_args()

    if sys.version_info[:2] != (3, 12):
        parser.exit(1, f"Esperado Python 3.12, encontrado {sys.version.split()[0]}.\n")
    if args.require_non_root and os.geteuid() == 0:
        parser.exit(1, "O contêiner deve executar com usuário não root.\n")

    check_stack()
    print(f"Python {sys.version.split()[0]}")
    for package in ("pandas", "pyarrow", "plotly", "streamlit"):
        print(f"{package} {version(package)}")
    print("Smoke OK")


if __name__ == "__main__":
    main()
