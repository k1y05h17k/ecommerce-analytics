.DEFAULT_GOAL := help
.PHONY: help build up down logs test lint format check lab

help:
	@printf '%s\n' \
	  'build  Constrói a imagem do Streamlit' \
	  'up     Inicia o Streamlit em 127.0.0.1:8501' \
	  'down   Encerra os serviços e preserva os notebooks' \
	  'logs   Acompanha os logs do Streamlit e do Lab' \
	  'test   Executa os testes com Pytest' \
	  'lint   Verifica o código com Ruff' \
	  'format Formata o código com Ruff' \
	  'check  Valida lock, lint, formatação e testes' \
	  'lab    Inicia o JupyterLab em 127.0.0.1:8888'

build:
	docker compose build app

up:
	docker compose up -d --build app

down:
	docker compose --profile lab down

logs:
	docker compose --profile lab logs -f app lab

test:
	uv run --locked pytest

lint:
	uv run --locked ruff check .

format:
	uv run --locked ruff format .

check:
	uv lock --check
	uv run --locked ruff check .
	uv run --locked ruff format --check .
	uv run --locked pytest

lab:
	docker compose --profile lab up -d --build lab
