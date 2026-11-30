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

Em execução por OPS após autorização humana registrada em EV-2-ATIVACAO-AUTORIZADA. A [infraestrutura candidata](../../infrastructure/README.md) reúne configuração local, Compose e smoke. A revisão estática passou. A resolução e auditoria das dependências e o smoke em Python 3.12 e Docker dependem de ambiente autorizado com acesso ao índice de pacotes e ao daemon.

### Critérios de aceite do GATE 2

- Verificar FND-1C-04 (LOW) e registrar a evidência aplicável ao ambiente para ENG-SEC-001 conforme o [catálogo](../engineering-standards/ENG-catalog.yaml). Consultar a disposição no [índice de evidências](../governance/runtime/evidence-index.yaml).
