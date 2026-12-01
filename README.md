# E-Commerce Analytics

Infraestrutura local para estudar comércio, logística e satisfação no e-commerce brasileiro. O Streamlit abre com um estado vazio. O smoke exercita a stack com dados sintéticos.

## Pré-requisitos e instalação

Use Docker com Compose e Buildx, Git, Make e [uv 0.13.10](https://docs.astral.sh/uv/getting-started/installation/). O runtime candidato é CPython 3.12.16. O uv instala o interpretador de projeto sem alterar o Python global.

```sh
uv python install 3.12.16
uv lock --python 3.12.16
uv sync --locked --python 3.12.16 --no-build
make check
```

Na primeira resolução, confirme o `uv.lock` gerado e inclua-o na revisão. Em checkouts seguintes, use `uv lock --check` e `uv sync --locked`. O build também exige o lock. [Validação do GATE 2](infrastructure/README.md)

## Streamlit

Execute `make up` e abra `http://127.0.0.1:8501`. Use `make logs` para acompanhar os serviços e `make down` para encerrá-los. No ambiente local, execute `uv run --locked streamlit run app/main.py --server.address=127.0.0.1 --browser.gatherUsageStats=false`.

## JupyterLab

Crie `.env` a partir de `.env.example` se ele ainda não existir. Gere um hash a partir de uma senha exclusiva por meio do prompt interativo:

```sh
uv run --locked --group lab python -c 'from jupyter_server.auth import passwd; print(passwd())'
```

Preencha `JUPYTER_PASSWORD_HASH` em `.env` com o hash entre aspas simples. Execute `make lab`, abra `http://127.0.0.1:8888/lab` e informe a senha no navegador. O volume de notebooks é preservado por `make down`.

## Testes e limites

Use `make test`, `make lint`, `make format` e `make check`. Para testar dentro do contêiner, execute `make build` e `docker compose run --rm smoke`.

As portas são publicadas apenas no loopback do host. A primeira resolução e o build exigem acesso ao índice de pacotes e aos registries. O histórico dos resultados, a auditoria e a fixação dos digests estão no [guia de validação](infrastructure/README.md).
