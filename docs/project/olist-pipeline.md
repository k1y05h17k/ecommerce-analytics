# Pipeline Olist v2

A entrada são os nove CSVs do [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/olistbr/brazilian-ecommerce/home/), versão 2, publicado por Olist e colaboradores sob CC BY-NC-SA 4.0. O manifesto local `data/raw/acquisition-manifest.json` registra a origem, a data de aquisição, o tamanho e o SHA-256 de cada CSV. O perfil estrutural existente em `data/processed/olist-raw-profile.json` documenta colunas, contagens e campos vazios.

## Execução e leitura

Na raiz do projeto, com Python 3.12.16 e uv:

```sh
make download-data
make etl
make test
make lint
```

Com Raw verificado, basta `make etl` para processar ou revalidar o dataset sem acesso ao Kaggle. Use `make etl` duas vezes para verificar a equivalência lógica. A segunda execução confere os arquivos publicados e compara schema, ordem e conteúdo dos onze Parquets antes de reutilizar a geração. A publicação usa um manifesto único em `data/processed/etl-manifest.json`. Seus caminhos relativos a `data/` identificam os arquivos Processed, Analytics e o relatório `quality.json`. O consumidor deve ler o manifesto uma vez para selecionar uma geração consistente.

O pipeline confere os hashes Raw antes e depois da execução. Cada arquivo é escrito com Zstandard em staging local e relido para validar schema, contagem e conteúdo. Depois de instalar as duas camadas, o ETL troca o manifesto atomicamente. Uma trava local serializa os ETLs no Ubuntu. O manifesto inclui versão, SHA-256, tamanho, schema, contagem e entradas de cada Parquet. Os artefatos usam diretórios identificados por geração em `data/processed/etl/` e `data/analytics/etl/`. Gerações anteriores podem continuar disponíveis para leitores da publicação anterior. Os dados e manifestos locais ficam fora do Git.

A execução por estágio registra dataset, linhas de entrada e saída, linhas rejeitadas, alertas, duração e status. Os logs omitem conteúdo de registros e comentários. Incompatibilidade de schema ou de chave obrigatória impede a publicação dessa execução. O Processed preserva todas as linhas tipáveis, inclusive órfãos, duplicados e valores fora do domínio semântico identificados no relatório.

## Inventário, dicionário e schema

O [contrato executável](../../src/validation/olist_schema.py) enumera todos os nomes de coluna, tipos e nulabilidade. Identificadores hexadecimais, prefixos de CEP, nomes, comentários e categorias são strings. Prefixos de CEP retêm zeros à esquerda. A leitura converte campos vazios em nulos. Os valores monetários em BRL usam decimal com escala de dois dígitos. Os timestamps da fonte são gravados com precisão de milissegundos, sem atribuição de fuso. Quantidades, sequências, notas e dimensões inteiras usam int64. Coordenadas usam float64.

| Tabela Processed | Linhas | Campos e significado |
|---|---:|---|
| `orders` | 99.441 | `order_id` identifica o pedido e `customer_id` liga o cadastro associado. `order_status` registra o estado operacional. `order_purchase_timestamp`, `order_approved_at`, `order_delivered_carrier_date`, `order_delivered_customer_date` e `order_estimated_delivery_date` registram compra, aprovação, entrega ao transportador, entrega ao cliente e previsão. Aprovação e entregas observadas podem faltar. |
| `order_items` | 112.650 | `order_id` e `order_item_id` identificam a linha do pedido. `product_id` e `seller_id` apontam para produto e vendedor. `shipping_limit_date` é o limite para expedição. `price` e `freight_value` são preço e frete do item. |
| `customers` | 99.441 | `customer_id` identifica o cadastro associado a uma compra. `customer_unique_id` agrupa compras do mesmo cliente. `customer_zip_code_prefix`, `customer_city` e `customer_state` registram prefixo de CEP, cidade e UF. |
| `products` | 32.951 | `product_id` identifica o produto. `product_category_name` é o rótulo original. `product_name_lenght` e `product_description_lenght` são comprimentos de texto, com a grafia da fonte. `product_photos_qty` conta fotos. `product_weight_g` é o peso em gramas. `product_length_cm`, `product_height_cm` e `product_width_cm` registram dimensões em centímetros. Os atributos são opcionais. |
| `sellers` | 3.095 | `seller_id` identifica o vendedor. `seller_zip_code_prefix`, `seller_city` e `seller_state` registram prefixo de CEP, cidade e UF. |
| `order_payments` | 103.886 | `order_id` e `payment_sequential` identificam a entrada de pagamento. `payment_type` representa o meio, `payment_installments` o número de parcelas e `payment_value` o valor da entrada. |
| `order_reviews` | 99.224 | `review_id` é o identificador informado pela fonte e `order_id` liga o pedido. `review_score` é a nota de 1 a 5. `review_comment_title` e `review_comment_message` são textos opcionais preservados no Processed. `review_creation_date` e `review_answer_timestamp` registram criação e resposta. |
| `geolocation` | 1.000.163 | `geolocation_zip_code_prefix`, `geolocation_city` e `geolocation_state` descrevem o prefixo e os nomes de localidade informados. `geolocation_lat` e `geolocation_lng` registram latitude e longitude. O prefixo associa-se a várias observações. |
| `category_translation` | 71 | `product_category_name` é a chave em português e `product_category_name_english` é o rótulo correspondente em inglês. |

## Qualidade e cardinalidade observadas

O relatório local registra regra, dataset, coluna, quantidade, percentual sobre as linhas da tabela, severidade, tratamento, justificativa e impacto. As taxas são por regra. Uma linha pode aparecer em mais de uma regra. As contagens de chaves e de relacionamentos distinguem linhas sem par, chaves repetidas e projeção do tamanho de uma junção interna. Os merges efetivos declaram `validate` e registram as contagens de entrada, saída e linhas sem par.

- Os grãos de pedidos, itens, clientes, produtos, vendedores, pagamentos e tradução passaram nos testes de chave. `customer_id` foi 1:1 com pedidos. `customer_unique_id` teve 96.096 valores distintos e 6.342 linhas em grupos repetidos.
- Itens, pagamentos e avaliações tiveram relações N:1 com pedidos. Nenhum desses registros ficou órfão. Houve 775 pedidos sem item, 1 sem pagamento e 768 sem avaliação. Produtos e vendedores tiveram correspondência para todos os itens.
- As 99.224 avaliações contêm 1.603 linhas em grupos com `review_id` repetido. A combinação `(order_id, review_id)` foi única nesta versão. Todos os escores estavam no domínio. Título e mensagem faltaram em 87.656 e 58.247 linhas, respectivamente. Para Analytics, seleciona-se a avaliação válida mais recente pelo horário de resposta e, em seguida, pela data de criação. Empates usam `review_id` crescente e ordem de origem. A seleção consolida 551 avaliações excedentes em 547 pedidos. Uma nota fora de 1–5 ou resposta anterior à criação torna a avaliação inelegível. O relatório sinalizou 64 criações anteriores ao dia de compra. Essas datas ficam disponíveis para auditoria. A elegibilidade de satisfação usa a nota e a ordem interna de criação e resposta, pois a análise solicitada não usa o intervalo entre compra e criação da avaliação. O Processed guarda todas.
- CEP de geolocalização teve 19.015 valores distintos. Houve 390.005 linhas em grupos de duplicatas exatas, com 261.831 ocorrências além da primeira de cada grupo. Os vínculos de clientes e vendedores com geolocalização foram N:N, com 278 e 7 linhas sem par, respectivamente. A junção bruta de clientes e geolocalização projetaria 15.083.455 linhas internas. Analytics usa cidade, CEP e UF do cadastro de clientes.
- A categoria original faltou em 610 produtos, associados a 1.603 itens. Outros 13 produtos tiveram categoria presente sem tradução, associados a 24 itens. As categorias em português são preservadas. Nulos de categoria e falta de tradução continuam distinguíveis.
- A qualidade registrou nulos nos marcos de pedidos e inversões cronológicas. Oito pedidos com status entregue não tinham data efetiva. A elegibilidade logística requer status entregue, entrega efetiva em ou após a compra e previsão em ou após o dia da compra. Anomalias nos marcos intermediários permanecem no relatório. Datas estimadas representam dias de calendário. Para pontualidade diária, o contrato futuro deve comparar a data de calendário da entrega efetiva com a data estimada.
- Preço, frete e pagamentos não apresentaram valores negativos. Itens Analytics conservou cada chave e cada valor de preço e frete. A soma de controle manteve R$ 13.591.643,70 de preço e R$ 2.251.909,54 de frete. Os fatos de itens, pagamentos e avaliações permanecem independentes.

## Grãos, elegibilidade e suporte acadêmico

`orders_analytics` conserva os 99.441 pedidos estruturalmente válidos com status, compra, estimativa, entrega efetiva, localização, avaliação selecionada e flags booleanas `logistics_eligible` e `review_eligible`. Houve 96.470 pedidos elegíveis para logística e 98.673 com avaliação selecionada. `order_items_analytics` conserva 112.650 itens, dois identificadores do grão, produto, rótulos de categoria, vendedor, UF do vendedor, preço e frete. Todos os itens tiveram `amount_eligible` verdadeiro nesta distribuição. Para recortes por data ou UF do cliente, fatos de item podem usar `order_id` em uma junção N:1 validada com os pedidos.

| Requisito | Entradas disponíveis |
|---|---|
| VIZ-001 | Pedido único, timestamp de compra e status para recortes mensais. |
| VIZ-002 | Item único, preço decimal, categoria original, tradução opcional e flag monetária. |
| VIZ-003 | Compra e entrega efetiva em pedidos elegíveis para logística. |
| VIZ-004 | UF do cliente, previsão, entrega efetiva e elegibilidade logística. |
| VIZ-005 | Nota selecionada no domínio 1–5 e elegibilidade de avaliação. |
| VIZ-006 | Combinação das flags de avaliação e logística com as duas datas de entrega. |

Essas tabelas fornecem grão, fonte, campos, flags, tratamento de nulos e invariantes para o [contrato de métricas](../architecture/metric-contract.yaml). Períodos parciais, ausência de avaliação e limites da população Olist afetam a generalização. A escolha dos denominadores e a comparação de coortes ficam para o gate de métricas. Para satisfação, o desempate privilegia o registro válido mais recente e pode ocultar respostas anteriores. Uma análise em nível de avaliação deve consultar o Processed.

## Matriz de rastreabilidade do GATE 3

Os títulos de DE-001 a DE-004 foram reconstruídos a partir do escopo original do lote A e formalizados por autorização humana. DE-005 a DE-015 seguem os lotes B e C. A matriz registra verificações técnicas. O [parecer independente transferido pelo operador](decisions.md#d-007--aceite-humano-final-do-gate-3) foi READY_WITH_REMARKS. Os IDs remetem ao [índice de evidências](../governance/runtime/evidence-index.yaml).

| ID | Requisito existente | Artefato | Método de validação | Evidência | Resultado técnico e limites |
|---|---|---|---|---|---|
| DE-001 | Dataset Acquisition — aquisição oficial, automatizada, reproduzível e com versão fixa | `src/ingestion/acquire_olist.py`, `Makefile`, `uv.lock` | Conferir versão fixa e registros da execução e da reutilização offline | EV-PRE-3-OLIST-V2, EV-3-ACQUISITION-RECONCILIATION | Olist v2 adquirida. Reutilização offline registrada. Receita de aquisição preservada. |
| DE-002 | Source, License and Attribution — origem, versão, licença, atribuição e manifesto documentados | `data/raw/acquisition-manifest.json` | Conferir a referência oficial e os metadados registrados no manifesto | EV-PRE-3-OLIST-V2 | Kaggle, Olist v2, CC BY-NC-SA 4.0, Olist e colaboradores. |
| DE-003 | Raw Data Integrity — nove CSVs originais preservados, SHA-256 verificados e proteção Git | `data/raw/acquisition-manifest.json`, `.gitignore` | Conferir inventário, tamanho e SHA-256 antes e depois do ETL e exclusão no Git | EV-PRE-3-OLIST-V2, EV-3-ETL-REAL | Nove CSVs e hashes preservados. Raw e manifesto ignorados pelo Git. |
| DE-004 | Data Profiling — perfil estrutural, contagens, tipos, nulos, valores distintos, chaves e anomalias | `data/processed/olist-raw-profile.json`, `src/validation/olist_schema.py`, relatório `quality.json` | Cruzar perfil Raw, schema tipado e relatório de qualidade | EV-3-RAW-PROFILE, EV-3-ETL-REAL | Nove tabelas com colunas, contagens e campos vazios. Tipos no schema e valores distintos de chaves e anomalias no relatório de qualidade. |
| DE-005 | Validar schema, chaves, tipos, nulabilidade e domínios | `src/validation/olist_schema.py`, `src/validation/olist_quality.py` | Fixtures negativas e validação sobre os CSVs oficiais | EV-3-ETL-TESTS, EV-3-ETL-REAL | Nove contratos, zero rejeições. Anomalias semânticas preservadas e registradas. |
| DE-006 | Quantificar problemas de qualidade, tratamento e impacto | Relatório `quality.json` indicado no manifesto ETL | Conferir regras, numeradores, percentuais e revisão técnica | EV-3-ETL-REAL | 37 regras com ocorrências. Taxas por tabela e regra. |
| DE-007 | Medir chaves, cobertura e cardinalidades | `src/validation/olist_quality.py`, `src/analytics/olist_tables.py`, relatório `quality.json` | Contar chaves e órfãos, validar merges e reconciliar valores | EV-3-ETL-REAL, EV-3-ETL-TESTS | Cinco merges validados. CEP é N:N e permanece fora dos merges analíticos. |
| DE-008 | Compor o ETL conforme a arquitetura | `src/olist_etl.py` | Executar localmente com base completa e verificar estágios e saídas | EV-3-ETL-REAL | Pipeline completo publicado. Execução no Ubuntu. |
| DE-009 | Publicar Processed tipado, com linhagem | `data/processed/etl-manifest.json` e Parquets referenciados | Reler cada saída e verificar schema, linhas e SHA-256 | EV-3-ETL-REAL | Nove Parquets, 1.550.922 linhas. |
| DE-010 | Publicar Analytics nos grãos pedido e item | Analytics referenciado no manifesto ETL | Conferir unicidade, campos, flags e reconciliação | EV-3-ETL-REAL, EV-3-ETL-TESTS | 99.441 pedidos e 112.650 itens. Uma avaliação válida selecionada por pedido. |
| DE-011 | Garantir publicação segura e reexecução determinística | `src/olist_etl.py`, manifesto ETL | Comparar as duas execuções reais e exercitar falha em fixture | EV-3-ETL-REAL, EV-3-ETL-TESTS | Onze Parquets logicamente equivalentes e geração reutilizada. Trava local no Ubuntu. |
| DE-012 | Verificar testes automatizados e integração real | `tests/test_olist_etl.py`, `tests/test_acquire_olist.py` | Pytest em fixtures, Ruff e integração real separada | EV-3-ETL-TESTS, EV-3-ETL-REAL | 18 testes na suíte reportada e 11 testes de ETL na revisão final. |
| DE-013 | Registrar observabilidade por estágio | `src/olist_etl.py`, logs das duas execuções | Inspecionar campos e logs de execução | EV-3-ETL-REAL | Logs locais com contagens, duração e estado. Conteúdo dos comentários omitido. Evidência de log é local. |
| DE-014 | Documentar inventário, schema, qualidade, linhagem e limites | Este documento, perfil, manifesto e relatório | Conferir referências e cruzar documentação com artefatos | EV-3-ETL-REAL, EV-3-RAW-PROFILE, EV-3-TRACEABILITY-REVIEW | Documentação e referências conferidas. |
| DE-015 | Disponibilizar execução reproduzível no Makefile | `Makefile`, `uv.lock` | Conferir alvos, execução real de ETL e resultados de teste e lint | EV-3-ETL-REAL, EV-3-ETL-TESTS, EV-3-ACQUISITION-RECONCILIATION | Execução local verificada. Docker permanece fora desta verificação. |
