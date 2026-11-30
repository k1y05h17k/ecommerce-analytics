# Ambiente do GATE 2

O smoke usa dados sintéticos em memória. Ele verifica a ida e volta Pandas → Parquet → Pandas via PyArrow, a construção de uma figura Plotly e a renderização Streamlit via AppTest. O Python alvo é 3.12, conforme a arquitetura. [Arquitetura](../docs/architecture/overview.md)

## Verificação local e no Compose

Em um host com Python 3.12 e acesso ao índice de pacotes:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python infrastructure/smoke.py
.venv/bin/python -m pip freeze > requirements.lock
```

Com acesso ao daemon Docker:

```sh
docker compose config --quiet
docker compose build smoke
docker compose run --rm smoke
```

As versões em `requirements.txt` fixam as dependências diretas candidatas. O aceite de ENG-DEVOPS-001 requer resolver e auditar também as transitivas, adotar o lock validado nos dois caminhos de instalação e fixar a imagem base por digest. Use `pip-audit -r requirements.lock` em um ambiente de ferramentas separado com acesso à base de advisories. Registre a versão do auditor, o resultado, a versão efetiva do Python e as referências da imagem.

Pytest e Jupyter podem ser instalados em um ambiente de desenvolvimento quando houver testes e notebooks do projeto. Ruff, Mypy e Bandit ficam para a avaliação de lint, tipagem e segurança quando houver código de aplicação. Avalie Pandera junto aos schemas do GATE 3. NumPy é resolvido como dependência da stack.

## Aceite de segurança

O serviço declara UID/GID 10001, filesystem somente leitura, escrita temporária em `/tmp`, rede desativada, capabilities removidas e elevação de privilégios bloqueada. O Compose não publica portas nem monta dados. O Git exclui arquivos de ambiente, dados e credenciais AWS. O contexto de build inclui apenas os arquivos necessários ao smoke.

A revisão estática cobre esses controles. FND-1C-04 permanece em aceite sob ENG-SEC-001. A validação no ambiente autorizado deve conferir usuário efetivo e controles de execução, revisar segredos no checkout com histórico e verificar licença, atribuição e proteção do Raw quando o insumo oficial estiver disponível. Os limites de entrada devem ser verificados quando houver uma interface que receba dados. [Critérios do GATE 2](../docs/project/backlog.md#critérios-de-aceite-do-gate-2)
