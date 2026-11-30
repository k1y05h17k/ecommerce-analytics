# Compatibilidade entre ferramentas

NATIVE indica capacidade documentada ou exposta. CONFIGURED exige teste da configuração. WORKFLOW indica procedimento canônico. UNAVAILABLE indica restrição observada nesta sessão. UNVERIFIED indica evidência insuficiente para o ambiente avaliado.

| Capacidade | Codex | Claude Code |
|---|---|---|
| Descoberta de instruções | NATIVE via AGENTS.md | NATIVE via CLAUDE.md |
| Definição de agentes | WORKFLOW pelo registry | NATIVE para subagentes próprios. WORKFLOW para o registry |
| Delegação e subagentes | NATIVE, ferramentas expostas na sessão | NATIVE, documentação |
| Contexto independente | NATIVE, documentação de subagentes | NATIVE, documentação de subagentes |
| Permissões | NATIVE, sandbox observado | NATIVE, documentação |
| Hooks | UNVERIFIED nesta sessão | NATIVE, documentação |
| Paralelismo | NATIVE, ferramentas expostas. WORKFLOW para seleção | NATIVE, documentação. WORKFLOW para seleção |
| Isolamento por worktree | UNAVAILABLE no workspace atual | UNVERIFIED no cliente. UNAVAILABLE no workspace atual |
| Compactação | NATIVE na sessão | NATIVE, documentação |
| Retomada | WORKFLOW pelo estado canônico. Nova sessão UNVERIFIED | NATIVE para sessões. WORKFLOW pelo estado canônico. Retomada do projeto UNVERIFIED |

Fontes reutilizadas do GATE 0 e do GATE 1A. [Codex](https://learn.chatgpt.com/docs/agent-configuration/subagents) · [Instruções Codex](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex) · [Claude Code](https://code.claude.com/docs/en/how-claude-code-works) · [Recursos Claude Code](https://code.claude.com/docs/en/overview)

Os nove papéis estão definidos no workflow. Configuração nativa de adaptadores, execução de subagentes e revisão independente exigem evidência própria. Neste gate, a execução direta e as verificações do orquestrador têm autoria única.
