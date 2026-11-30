# Decisões consolidadas

## D-001 — Dados e arquitetura

Usar a distribuição oficial completa do [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) como insumo. Arquitetura modular local em CPU com Pandas, PyArrow/Parquet e dashboard Streamlit/Plotly. Python 3.12 é candidato inicial. A compatibilidade é uma tarefa do ambiente.

Analisar no grão de pedido e no de item de pedido. Validar cardinalidade, reconciliar contagens e valores e explicitar coortes. Investigar a associação observacional entre desempenho comercial, logística e satisfação.

## D-002 — Escopo acadêmico e governança

O escopo acadêmico e visual consta dos [requisitos](requirements.md). Segmentação e ordem dos gates constam do [backlog](backlog.md). O GATE 1 requer aprovação de 1A, 1B e 1C. O GATE 5 requer aprovação de 5A e 5B.

## ADR-001 — Local canônico da governança

**Contexto.** A governança precisa manter políticas, estado e evidências compartilhados entre sessões e ferramentas.

**Restrição.** Nesta sessão, o sandbox apresenta `.agents/` e `.git/` como montagens somente leitura. A inicialização do Git cabe ao responsável em ambiente autorizado.

**Alternativas.** Foram avaliadas a adoção de `docs/governance/`, já operacional, e a migração para `.agents/` após autorização de escrita.

**Decisão aprovada.** Adotar `docs/governance/` como diretório canônico, com `policies/`, `runtime/` e `validate.py`. Reservar `registry.yaml`, `definitions/`, `contracts/`, `workflows/` e `runtime/handoffs/` para implementação no GATE 1B. A aprovação original abrangeu o layout.

**Consequências.** Manter uma única cópia das políticas e dos índices. Enquanto Git estiver indisponível, usar SHA-256 e comparar fingerprints. SHA-256 detecta mudanças nas entradas e tem alcance distinto do histórico e da revisão de diffs.

**Compatibilidade.** Preservar `AGENTS.md` e `CLAUDE.md` como entradas específicas, com leitura explícita das referências. Tratar funcionalidades nativas como adaptadores após verificar seu suporte. Manter definições, contratos e políticas somente na fonte canônica.

**Revisão futura.** Reavaliar se houver mudança comprovada nas capacidades das ferramentas, falha de retomada ou restrição ambiental que impeça a manutenção do layout. Qualquer mudança exige aprovação humana.

## D-003 — Aprovação do GATE 1A e início do GATE 1B

GATE 1A aprovado como APPROVED_WITH_REMARKS, com [pendências registradas](backlog.md#pendências-de-governança). Início de 1B autorizado. Os papéis, contratos e fluxos usam o ADR-001 e foram aprovados com as ressalvas registradas no backlog.

## D-004 — Aprovação do GATE 1B e início do GATE 1C

GATE 1B aprovado como APPROVED_WITH_REMARKS. Início de 1C autorizado. A [arquitetura detalhada](../architecture/overview.md) deriva de D-001 e aguarda aceite. O GATE 2 conserva a responsabilidade de validar a stack.

## D-005 — Aceite humano final do GATE 1C

A pessoa responsável aprovou o GATE 1C como APPROVED_WITH_REMARKS na mensagem «GATE 1C — FINAL HUMAN ACCEPTANCE». O parecer independente COMPLETE_WITH_REMARKS foi reportado com 18 PASS, 2 PASS_WITH_REMARKS, 0 FAIL e 0 BLOCKED. A mensagem confirma independência operacional, sandbox somente leitura, confirmação independente de FND-1C-01 e prontidão arquitetural para o GATE 2.

O [índice de evidências](../governance/runtime/evidence-index.yaml) registra o resumo humano em EV-1C-QA-PARECER-FINAL-REPORTADO e o aceite em EV-1C-ACEITE-HUMANO-FINAL. O parecer integral, a matriz de resultados por critério, os logs e os fingerprints originais ficaram indisponíveis nesta sessão. A verificação direta nesta sessão abrangeu os registros locais e as referências da decisão.

FND-1C-01 e FND-1C-02 foram encerrados como RESOLVED por decisão humana. FND-1C-03 (LOW) foi aceito como ressalva de evidência histórica. FND-1C-04 (LOW) foi transferido para os [critérios de aceite do GATE 2](backlog.md#critérios-de-aceite-do-gate-2) com ENG-SEC-001. O início do GATE 2 aguarda autorização humana.
