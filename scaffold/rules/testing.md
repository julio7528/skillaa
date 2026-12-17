# Testes

Não há teste automatizado de execução de bot. O que existe é checagem estática e conferência pós-upload — e nenhuma das duas prova que o robô roda.

## Antes de publicar

```bash
uv run python tools/validate_bot.py Automations
```

| Checagem | Pega |
|---|---|
| `SCHEMA` | Violação do `tools/aa-taskbot.schema.json` |
| `ROOT` | Seção de raiz faltando |
| `VAR` | Nome de variável duplicado |
| `NODE` | `uid` repetido, inclusive entre arquivos |
| `EXPR` | `$variavel$` sem declaração |
| `VARLIT` | Variável dentro de `string` em vez de `expression` |
| `MAN` | Manifest: ordem de build, ciclo, `DESIGN_ONLY` sem `warning` |

Um resultado limpo vale pouco sozinho, principalmente sobre bot com `nodes` vazio, onde o schema tem pouco a rejeitar. Antes de confiar:

```bash
uv run python tools/validate_bot.py --self-test
```

Ele sabota documentos de propósito e confirma que cada checagem dispara.

## Ao publicar

O deploy roda a validação sozinho e aborta se falhar — não existe flag para pular. Depois de cada `PUT` ele confere duas vezes:

1. metadados: `size > 0`, senão o conteúdo não gravou;
2. conteúdo relido: variáveis, número de nós e versões de pacote batendo com o enviado.

Divergência aborta e os bots seguintes não sobem. `--no-strict-verify` reporta e segue, para diagnóstico.

Se o Control Room devolver `hasErrors=true` nos metadados, a objeção é dele ao conteúdo: abra o bot no Bot Editor.

## Depois de publicar

```bash
uv run python tools/pull_bots.py <main_id> --out Baixados
diff -r "Baixados/Automation Anywhere/Bots/..." Automations
```

O `/dependencies` do main listar os filhos é o sinal de que a amarração funcionou. Vazio significa `taskbotFile` no formato errado.

## O que nada disso cobre

Seletor de tela, estado do navegador, credencial, permissão, Bot Agent, planilha real. Isso só aparece rodando no Control Room, e rodar é decisão do humano: deploy e execução são operações separadas.
