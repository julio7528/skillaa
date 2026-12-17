# Convencoes

## Nomenclatura

{{NAMING_STATUS}}

| Assunto | Situacao | Convencao |
|---|---|---|
| Variavel | {{NAMING_VAR_STATUS}} | {{NAMING_VAR}} |
| Task e subtask | {{NAMING_TASK_STATUS}} | {{NAMING_TASK}} |
| Input e output | {{NAMING_IO_STATUS}} | {{NAMING_IO}} |
| Idioma | {{NAMING_LANG_STATUS}} | {{NAMING_LANG}} |

## Serializacao

Estas nao sao preferencia, sao regras que o Control Room impoe e que falham em silencio quando ignoradas.

| Regra | Errado | Certo |
|---|---|---|
| Variavel so resolve em `expression` | `{"type":"FILE","string":"file://$iPath$"}` — o Editor escapa e mostra `$$iPath$$` | `{"type":"FILE","expression":"file://$iPath$"}` |
| `taskbotFile` e URI | `Automation Anywhere\Bots\...\Child` — salva, mas o filho nao fica amarrado | `repository:///Automation%20Anywhere/Bots/.../Child` |
| `hasErrors` e escrito, nao reportado | `?hasErrors=true` deixa o bot marcado com erro | `?hasErrors=false` |
| Versao de pacote vem do Control Room | chutar uma versao | resolver em `POST /v3/packages/package/list`; bot novo nasce na atual, bot existente mantem a sua |

Um `$` de cada lado. Concatenacao (`file://$iFolder$\$iPattern$`), indice (`$vRecord[0]$`) e metodo (`$n.Number:toString$`) funcionam dentro de `expression`.

## Acoes

Antes de escrever o JSON de uma acao, consulte nesta ordem:

1. `uv run python tools/action_lookup.py <Pacote> <comando>` — catalogo destilado de bots reais do Control Room. E a evidencia mais forte.
2. `--diffs` do mesmo comando, quando a versao alvo nao for a mais recente. Forma de uma versao nao vale para outra.
3. As referencias da skill `automation-anywhere-skill`.
4. Nada. Sem evidencia, o bot sai com `nodes: []` e a lacuna vai documentada — nunca com `commandName` inventado.
