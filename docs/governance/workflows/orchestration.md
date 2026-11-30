# Orquestração

Use o [registry](../registry.yaml), o [DAG](dag.yaml) e o [contrato de handoff](../contracts/handoff.yaml). Cada tarefa deve ter gate autorizado, entradas e dependências satisfeitas. O DAG descreve precedências, sem disparo automático. A autorização do gate prevalece sobre oportunidades de paralelismo. BA representa os requisitos já aprovados no GATE 0. As duas passagens por ARCH são tarefas distintas.

| Nível | Aplicação |
|---|---|
| A | Execução direta para tarefa simples, conhecida e de baixo risco, com um responsável. |
| B | Especialização com entradas e saídas definidas e benefício justificável. |
| C | Revisão independente para mudanças críticas, métricas, integridade, segurança e gates que a requerem. |
| D | Execução paralela quando a análise de dependências, propriedade, autorização e custo permitir. |

Escolha o menor nível suficiente. Antes de delegar, avalie complexidade, risco, contexto adicional, especialização, independência, custo do handoff e alternativa determinística. Registre motivo, nível, responsável, escopo de escrita e referências de entrada na tarefa ou handoff. Use [as metas existentes](../policies/token-budget.md). Evite reuniões simuladas, debates sem objetivo e revisões redundantes.

Cada categoria tem o proprietário definido no registry por referência à definição do papel. Para artefatos compartilhados, o ORCH designa um único proprietário para escrever e registra revisores e escopo antes da execução. Sem Git ou worktrees, serialize alterações e permita apenas revisões independentes de leitura em paralelo. Com isolamento autorizado, paralelismo de escrita ainda exige pré-requisitos, escopos disjuntos, propriedade atribuída e benefício superior ao custo. Registre a justificativa inclusive quando escolher execução sequencial.

O especialista que produziu alteração crítica não pode aprová-la. Registre autoria e identidade do revisor, preserve evidências e solicite revisão humana quando não houver revisor independente autorizado. Parecer técnico e aprovação humana do gate são registros distintos. Uma conferência pelo autor é uma autoavaliação.

Persista o mínimo necessário para retomar. O proprietário publica referências, resultado e próxima ação pelo contrato de handoff.
