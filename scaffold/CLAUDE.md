# {{PROJECT}}

Task Bots do Automation 360 em arquitetura modular, com as ferramentas que validam, publicam e leem de volta do Control Room.

```
Automations/          os bots
  Commons/<Sistema>/  módulos reutilizáveis, um por sistema
  <Area>/<Robo>/      robôs de processo (main + automation-manifest.json)
  Templates/          frameworks de bot capturados do Control Room
tools/                scripts que o humano roda
Actions/              catálogo de ações extraído do Control Room (gerado, não versionado)
.claude/rules/        as regras deste projeto
```

## Ferramentas

| Comando | Para quê |
|---|---|
| `uv sync` | Prepara o ambiente. Dependência única: `jsonschema` |
| `uv run python tools/validate_bot.py Automations` | Valida os JSON. Roda sozinho antes de todo deploy |
| `uv run python tools/apply_framework.py Automations --author "{{AUTHOR}}"` | Envelopa os bots no framework do projeto |
| `uv run python tools/deploy_bots.py --main <MAIN.json> --folder <id> --apply` | Publica a árvore. Sem `--apply` é dry-run |
| `uv run python tools/pull_bots.py <bot_id>` | Baixa um bot e todas as filhas |
| `uv run python tools/download_actions.py <folder_id>` | Extrai o JSON real de cada ação usada numa pasta |
| `uv run python tools/build_action_reference.py` | Destila `Actions/` no catálogo técnico da skill |
| `uv run python tools/action_lookup.py <Pacote> <comando>` | Consulta esse catálogo, uma ação por vez |

Credenciais só do `.env` na raiz. Com `AA_LOGIN_MODE=api` os scripts se autenticam e renovam o token sozinhos; com `manual`, pedem um token novo no terminal quando expira.

## Regras

| Arquivo | Assunto |
|---|---|
| [architecture.md](.claude/rules/architecture.md) | Como o repositório é organizado e o que vai em main x child |
| [coding-standards.md](.claude/rules/coding-standards.md) | Convenções de nome e as regras de serialização que quebram em silêncio |
| [testing.md](.claude/rules/testing.md) | O que precisa passar antes de chamar um bot de pronto |
| [security.md](.claude/rules/security.md) | Credenciais, o que não entra no commit, e o limite entre deploy e execução |

## Estado

{{STATUS}}
