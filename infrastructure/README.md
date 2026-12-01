# Validação da infraestrutura do GATE 2

Execute em um terminal autorizado, na raiz do checkout. O [README](../README.md) cobre a instalação e o uso diário.

## Lock, imagens e auditoria

```sh
uv --version
uv python install 3.12.16
uv lock --python 3.12.16
uv lock --check
uv sync --locked --all-groups --python 3.12.16 --no-build
uv run --locked --all-groups python --version
uv pip check
make check
uv run --locked python infrastructure/smoke.py
docker buildx imagetools inspect python:3.12.16-slim-bookworm
docker buildx imagetools inspect ghcr.io/astral-sh/uv:0.13.10
```

O Dockerfile e o Compose usam as mesmas referências `nome:tag@sha256:digest` de índices OCI multiplataforma por padrão. Para um override explicitamente autorizado, defina `PYTHON_IMAGE` ou `UV_IMAGE` no ambiente ou no `.env` com a referência aprovada, incluindo o digest. Valores ausentes ou vazios no Compose usam os padrões fixados. O `uv.lock` deve vir da resolução real e acompanhar a revisão.

Audite o ambiente completo com um auditor em ambiente separado. O export fica em arquivo temporário.

```sh
audit_input=$(mktemp)
uv export --locked --all-groups --no-emit-project --no-hashes --format requirements-txt --output-file "$audit_input" &&
uvx --python 3.12.16 pip-audit --version &&
uvx --python 3.12.16 pip-audit --no-deps --disable-pip -r "$audit_input"
rm -f "$audit_input"
```

Registre versão, resultado e disposição dos achados. Pip-audit tem uso concreto para ENG-SEC-001. Mypy e Bandit ficam para avaliação quando houver código de aplicação com superfície suficiente. Pandera será avaliado junto aos schemas do GATE 3. NumPy entra como dependência transitiva da stack.

## Remediação direcionada de dependências

A auditoria anterior reportou 48 ocorrências, incluindo duplicidades. A pessoa responsável autorizou PyArrow 23.0.1, Streamlit 1.67.0 e Pillow 13.0.0 após relatar um dry-run no Ubuntu com Python 3.12, Pandas 2.3.3 e Plotly 6.5.0. O dry-run resolveu 36 pacotes em 311 ms e confirmou a seleção que supera o conflito entre Streamlit 1.54.0 e Pillow 13.0.0. O resultado posterior e sua correspondência com o export atual constam em EV-2-FINAL-REMEDIATION.

O manifesto já contém os pins e a constraint transitiva de Pillow. Rode os comandos no Ubuntu autorizado a partir do lock anterior, sem solicitar atualizações gerais. Revise o delta de versões diretas e transitivas necessário à resolução.

```sh
uv lock --python 3.12.16 &&
uv lock --check --python 3.12.16 &&
uv sync --locked --all-groups --all-extras --python 3.12.16 &&
uv run --locked --all-groups python --version &&
uv pip check &&
uv run --locked pytest -v &&
uv run --locked ruff check . &&
uv run --locked ruff format --check . &&
git diff --check
```

Audite somente depois de gerar e verificar o lock. Preserve a saída JSON para revisão dos IDs, aliases e versões corrigidas.

```sh
audit_input=$(mktemp)
uv export --locked --all-groups --all-extras --no-emit-project --no-hashes --format requirements-txt --output-file "$audit_input" &&
uvx --python 3.12.16 --from pip-audit==2.10.1 pip-audit --no-deps --disable-pip -r "$audit_input" --format json
audit_status=$?
rm -f "$audit_input"
printf 'Status da auditoria: %s\n' "$audit_status"
```

Execute novamente a seção **Build e execução** com o novo lock. Vincule as saídas aos hashes de `pyproject.toml`, `uv.lock`, `Dockerfile` e `compose.yaml`. O registro EV-2-UBUNTU-PRE-REMEDIACAO cobre o ambiente anterior.

## Build e execução

Siga o README para configurar o hash do Lab antes do teste. Execute as sondagens HTTP após os serviços iniciarem.

```sh
docker compose --profile lab --profile test config --quiet
make build
docker compose run --rm smoke
make up
make lab
curl -fsS http://127.0.0.1:8501/_stcore/health
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8888/api/contents
docker compose port app 8501
docker compose --profile lab port lab 8888
docker compose exec -T app id -u
docker compose --profile lab exec -T lab id -u
```

Confirme o bloqueio da API sem sessão (403 ou redirecionamento para login), teste o login no navegador e abra um notebook. Espere `127.0.0.1:8501`, `127.0.0.1:8888` e UID 10001 para ambos. O smoke cobre Parquet, Plotly e Streamlit com dados em memória. Ele roda sem rede. App e Lab usam a rede bridge para que o Docker publique as portas no loopback. O Lab grava notebooks em volume próprio. Os serviços usam rootfs somente leitura, removem capabilities e bloqueiam elevação de privilégios.

## Validação final isolada

No Ubuntu autorizado, use um terminal com acesso ao Docker, a imagem `ecommerce-analytics-app:local` já validada e as portas 8501 e 8888 livres. O roteiro usa projeto e volume temporários, credencial Argon2id sintética e um notebook sintético. Ele reconstrói o Lab afetado, testa senha ausente, login e API, verifica os controles em execução e recria o Lab com o mesmo volume. Após comprovar a persistência, remove somente o notebook e o volume temporários. Guarde a saída e o código de retorno para QA.

```sh
sha256sum Dockerfile compose.yaml pyproject.toml uv.lock infrastructure/jupyter_config.py infrastructure/validate_gate2.py tests/test_infrastructure.py &&
uv run --locked --group lab python infrastructure/validate_gate2.py
```

A auditoria reutilizada cobre as dependências Python do export, com os marcadores avaliados no Ubuntu. Os digests fixam a identidade das imagens. A análise de vulnerabilidades de imagens e pacotes do SO está fora da evidência disponível.

## Evidência e revisão

Registre os comandos, data, versões e saídas relevantes. Preserve hashes de senha, cookies e credenciais fora das saídas compartilhadas. Revise exclusões e conteúdo do checkout antes de versionar. O manifesto de licença e atribuição da distribuição oficial e os controles sobre Raw real dependem do insumo oficial. O aceite de FND-1C-04 sob ENG-SEC-001 depende da auditoria e confirmação dos controles em execução. [Backlog](../docs/project/backlog.md#critérios-de-aceite-do-gate-2) · [Evidências](../docs/governance/runtime/evidence-index.yaml)
