# Arquitetura do E-Commerce Analytics

[Decisões do projeto](../project/decisions.md) · [Requisitos e visualizações canônicos](../project/requirements.md) · [Padrões de engenharia](../engineering-standards/ENG-catalog.yaml)

Pipeline local em CPU, acionada explicitamente. As setas mostram o fluxo de dados e evidências.

```mermaid
flowchart LR
    Raw["CSV Raw"] --> Profile["Profiling"] --> Schema["Schema Validation"] --> Quality["Data Quality"] --> ETL["ETL"] --> Parquet["Processed Parquet"] --> Analytics --> Metrics --> Plotly --> Streamlit --> Storytelling
```

## Módulos, contratos e dependências

Dependências na tabela são imports internos permitidos. As demais passagens acontecem por artefatos ou valores explícitos. A composição da execução fica nos pontos de entrada que o gate de implementação estabelecer.

| Módulo | Dependências internas permitidas | Responsabilidade, entrada e saída |
|---|---|---|
| ingestion | — | Lê CSV oficiais somente para leitura. Produz inventário com hashes e profiling de colunas, contagens e nulos. |
| validation | — | Recebe tabelas e schemas explícitos. Verifica tipos, chaves, cardinalidades e elegibilidade e devolve resultados verificáveis. |
| transformation | validation | Recebe tabelas elegíveis. Converte tipos, reconcilia resultados e grava Parquet processado com manifesto. |
| analytics | — | Lê Parquet e aplica recortes e agregações com o grão na saída. |
| metrics | analytics | Calcula resultados a partir de coortes e agregados explícitos. Retorna unidade, numerador e denominador quando aplicáveis. |
| visualization | — | Converte resultados e configurações visuais em figuras Plotly. |
| app | analytics, metrics, visualization | Aplica filtros, compõe as figuras e apresenta metadados e estados vazios no Streamlit. |
| notebooks | analytics, metrics, visualization | Exploração reproduzível usando as mesmas funções. |
| tests | ingestion, validation, transformation, analytics, metrics, visualization, app | Verifica unidades, contratos e integração com fixtures. |

A documentação de storytelling referencia métricas, gráficos, coortes, resultados observados e limitações. O [contrato de métricas](metric-contract.yaml) será preenchido no GATE 4. Valor bruto dos itens, frete e pagamentos têm semânticas distintas. Valor bruto representa volume comercial e não mede lucro. Declare elegibilidade por status, principalmente ao comparar cancelados e entregues.

Os critérios de implementação do catálogo visual incluem agregação mensal e seleção de vendas quando semanticamente compatível em VIZ-001, valor bruto em VIZ-002, denominador explícito em VIZ-004 e a escala de 1 a 5 em VIZ-005. O GATE 4 fornece as evidências para as escolhas finais de VIZ-001 a VIZ-006.

## Layout planejado

```text
src/{ingestion,validation,transformation,analytics,metrics,visualization}/
app/
notebooks/
tests/
data/{raw,processed,analytics}/
docs/{architecture,governance,engineering-standards,project,academic,storytelling}/
```

Crie pastas quando houver artefato real. Prefira funções pequenas e testáveis, contratos explícitos e composição. Use tipagem para tornar fronteiras claras e escolha SOLID onde reduzir impacto de mudança. Evite camadas, hierarquias e generalizações sem caso de uso. Centralize regras de negócio compartilhadas.

## Stack e restrições

Python 3.12 é candidato. Pandas, NumPy quando necessário, PyArrow/Parquet, Plotly e Streamlit atendem ao fluxo local. Jupyter apoia a exploração e Pytest a verificação. Docker Compose e Git apoiam reprodução e versionamento. Avaliar necessidade e compatibilidade de Ruff, Mypy, Pandera, Bandit e pip-audit no GATE 2. A stack exclui computação distribuída e cloud. ML fica condicionado a requisito aprovado.

## Testes e riscos

GATE 3 cobre schema, conversão, cardinalidade, transformação, reconciliação e repetição idempotente em fixtures. GATE 4 testa métricas, coortes, denominadores e bordas. GATE 6 executa regressão, integração e smoke com entradas pequenas e determinísticas, usando a base integral para verificações justificadas. GATES 7 e 8 auditam evidências ACA e o roteiro. Priorize invariantes e riscos concretos.

Joins 1:N podem inflar totais. Audite cardinalidade e agregue no grão adequado antes do cruzamento. Ausências e períodos incompletos podem mudar denominadores. Registre cobertura e perdas por coorte. Examine vieses de seleção e trate associações como observacionais. Controle memória e tempo com medição local. As dependências ambientais permanecem no estado e no backlog.
