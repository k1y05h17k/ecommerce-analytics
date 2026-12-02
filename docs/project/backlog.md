# Backlog

O [estado](../governance/runtime/state.yaml) registra a posição operacional e os bloqueios.

| Gate | Trabalho e condição de avanço |
|---|---|
| 0 — Discovery | Estabelecer escopo, diagnóstico e proposta para aprovação. |
| 1A — Governança Token-First | Instituir política, persistência e validação. |
| 1B — Agentes, contratos e paralelismo | Aprovação de 1A. Definir contratos e distribuição do trabalho. |
| 1C — Arquitetura e padrões ENG-* | Aprovação de 1B. Definir arquitetura e padrões aplicáveis. |
| 2 — Infraestrutura e ambiente | Aprovação do GATE 1. Validar versões, dependências e acesso ao Docker. |
| 3 — Ingestão, ETL e qualidade dos dados | Ambiente validado e pacote oficial disponível. Reconciliar dados e documentar coortes. |
| 4 — EDA e métricas | Qualidade e coortes verificadas. Produzir métricas e evidências. |
| 5A — Visualização e UX | Métricas e evidências aprovadas. Definir apresentação e interação. |
| 5B — Implementação do dashboard | Aprovação de 5A. Implementar as visualizações e interações. |
| 6 — Qualidade, segurança e performance | Aprovação do GATE 5. Executar verificações técnicas. |
| 7 — Storytelling e documentação acadêmica | Dashboard validado e evidências rastreáveis. Preparar roteiro e vídeo. |
| 8 — Auditoria final e entrega | Documentação e preparação concluídas. Verificar requisitos e entregar. |

## T-1A — Governança Token-First

Responsável: orquestrador da sessão. Escopo: política, estado e índices, catálogo ENG-TOKEN e verificações T01–T10. Aceite humano com ressalvas. A inicialização do Git cabe ao responsável em ambiente autorizado.

### Pendências de governança

| Pendência | Condição de conclusão |
|---|---|
| Git e worktrees indisponíveis | Responsável disponibiliza checkout em ambiente autorizado e verifica isolamento. |
| Revisão por diff | Validar revisão incremental com histórico Git disponível. |
| Suíte integral | Executar a suíte integral em rodada dedicada. |
| Retomada nos dois clientes | Confirmar retomada em sessões novas do Codex e do Claude Code. |
| Hooks | Verificar suporte e execução no ambiente autorizado. |
| Isolamento nativo no Claude Code | Verificar em sessão autorizada com checkout disponível. |
| Revisão independente | Obter parecer de revisor distinto do autor para alterações críticas. |
| Economia efetiva de tokens | Medir em tarefas comparáveis quando houver telemetria verificável. |

## T-1B — Agentes, contratos e paralelismo

Responsável: ORCH. Entregar registry, definições, handoff, DAG, matriz de compatibilidade e T11–T22. Executar em nível A nesta tarefa, com verificações determinísticas e um único escritor. A validação de contratos e estrutura dispensa delegação. Aceite humano com ressalvas.

## T-1C — Arquitetura e padrões ENG

Responsável: ARCH. ORCH coordena o gate. Executar documentação e verificações determinísticas em sequência, com um escritor. A [arquitetura](../architecture/overview.md) referencia o catálogo, que indica regras aplicáveis por gate, autor e validador. GATE 1C encerrado com aceite humano APPROVED_WITH_REMARKS conforme [D-005](decisions.md#d-005--aceite-humano-final-do-gate-1c).

## T-2 — Infraestrutura e ambiente

GATE 2 encerrado como APPROVED_WITH_REMARKS por aprovação humana no Prompt 05.6. O parecer independente reportado foi READY_WITH_REMARKS. ORCH registrou o aceite em execução administrativa direta. [D-006](decisions.md#d-006--aceite-humano-final-do-gate-2)

### Critérios de aceite do GATE 2

- EV-2-OPERATIONAL-CLOSURE consolidou 20 PASS, 0 FAIL, 0 BLOCKED e 0 N/A. O parecer reportou fingerprints 7/7 e snapshot 19/19. [Índice de evidências](../governance/runtime/evidence-index.yaml)
- INF-006, INF-008, INF-009 e INF-014 foram reconciliados com o relato humano do Ubuntu e os fingerprints locais. O Lab foi reconstruído e o build/smoke do APP foi reaproveitado. Os IDs identificam o par de imagens, com associação individual aceita como ressalva.
- FND-1C-04 encerrado como RESOLVED_WITH_REMARKS no escopo do GATE 2. A auditoria reconciliada abrangeu dependências Python. [ENG-SEC-001](../engineering-standards/ENG-catalog.yaml)
- Licença do dataset, atribuição da fonte, proteção dos dados Raw, imutabilidade dos arquivos originais e rastreabilidade da ingestão ficam encaminhadas ao GATE 3.

## T-3 — Ingestão, ETL e qualidade dos dados

GATE 3 executado por autorização humana do Prompt 06, conforme confirmação no PRE-GATE 3. GATE 2 mantém o aceite registrado em D-006. A aquisição preparatória disponibilizou os nove CSVs oficiais da versão 2 e confirmou a licença e a atribuição. Evidência EV-PRE-3-OLIST-V2 no [índice](../governance/runtime/evidence-index.yaml).

DE é responsável pelo pipeline. ORCH coordena a transição e a execução sequencial com um escritor. A revisão independente de integridade precede o aceite final do gate.

Use `make download-data` para verificar ou disponibilizar a versão 2. Execute `uv run --locked python -m src.ingestion.profile_olist` para produzir o perfil local. Evidências EV-3-ACQUISITION-RECONCILIATION e EV-3-RAW-PROFILE.

Lotes B e C concluídos em execução sequencial por DE com coordenação ORCH. A análise de qualidade e a implementação foram conduzidas na mesma execução. A [documentação do pipeline](olist-pipeline.md) reúne contratos, resultados e comandos. Evidências EV-3-ETL-REAL e EV-3-ETL-TESTS. GATE 3 encerrado como APPROVED_WITH_REMARKS por [D-007](decisions.md#d-007--aceite-humano-final-do-gate-3).

A remediação reconciliou as evidências de transição e aquisição e publicou a [matriz DE-001 a DE-015](olist-pipeline.md#matriz-de-rastreabilidade-do-gate-3). A revisão anterior foi técnica da implementação. O parecer independente transferido pelo operador foi READY_WITH_REMARKS. Os findings anteriores foram encerrados.

O [contrato canônico de QA do GATE 3](../governance/contracts/gate-3-qa-review.yaml) registra os critérios QA-01 a QA-15 do Prompt 06.2 e orienta a revisão do [handoff T-3](../governance/runtime/handoffs/T-3.yaml).

O [handoff para DA](../governance/runtime/handoffs/T-3-to-DA.yaml) está preparado. O GATE 4 aguarda autorização humana.
