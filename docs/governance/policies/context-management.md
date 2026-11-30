# Gerenciamento de contexto

| Nível | Conteúdo |
|---|---|
| L0 | Entrada, objetivo, restrições críticas, estado e referências. |
| L1 | Tarefa vigente e definição do responsável. |
| L2 | Regras ENG-* aplicáveis. |
| L3 | Trechos de código, schemas, logs, testes e evidências sob demanda. |

Abra entrada → estado → tarefa → definição do responsável (quando existir) → regras aplicáveis → artefatos necessários. Links são referências e precisam ser abertos explicitamente. Consulte o [orçamento](token-budget.md) ao ampliar a leitura.

No [índice de contexto](../runtime/context-index.yaml), registre apenas artefatos reutilizáveis. Use SHA-256 do conteúdo enquanto Git estiver indisponível. Quando houver histórico disponível, use também diff para revisar o delta. Compare fingerprints e percorra as dependências registradas, inclusive transitivas. Reutilize o resumo de entradas válidas, marque mudanças como STALE e revalide antes do uso. Mudança de requisito exige revisão dos artefatos dependentes. Mudança de ambiente exige revisão das evidências afetadas. Resumo persistido é documentação local. Cache de tokens do provedor tem funcionamento próprio.

No [índice de evidências](../runtime/evidence-index.yaml), use VALID, STALE, FAILED ou PENDING. Reutilize VALID apenas com entradas, dependências, ambiente e critérios de aceite compatíveis e quando o gate permitir. Compare o fingerprint registrado com as entradas atuais. Se houver alteração, marque STALE e revalide as verificações afetadas. Reutilize resultados parciais apenas após conferir suas próprias entradas e critérios. Registre execução real com seu resultado e data. Registre simulações como fixtures de teste.

Antes de encerrar ou compactar, atualize estado, tarefa, decisões autorizadas, bloqueios e evidências nas respectivas fontes. Persista a próxima ação no estado. Na retomada, abra estado → tarefa → agente → regras → evidências.
