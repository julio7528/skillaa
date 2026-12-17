# Segurança

## Credenciais

- O token vem do `.env` na raiz, em tempo de execução. Em lugar nenhum mais: não em argumento de linha de comando, não em JSON de bot, não em manifest, não em log, não em mensagem de erro.
- `.env.example` existe com valor vazio. `.env` real nunca é versionado.
- Token colado em chat está exposto — revogue. Nenhum token que passou por conversa deve ser copiado para o `.env`.
- O `x-authorization` do Control Room dura cerca de 20 minutos. Falha no meio de um deploy é normal: renove e rode de novo, é idempotente.
- Credential Vault, senha e chave de API nunca aparecem em JSON gerado nem em exemplo.

## Fora do controle de versão

| Caminho | Por quê |
|---|---|
| `.env` | credencial |
| `.aa-deploy-state.json` | ids do workspace, específico do ambiente |
| `Baixados/`, `Template/` | conteúdo baixado do Control Room, pode ser de outra área |
| `Actions/` | catálogo extraído de bots da empresa |
| `.venv/` | ambiente |

Antes de um push novo, confira o que entrou:

```bash
git grep --cached -I -l -E "eyJhbGciOiJ|AA_AUTH_TOKEN=."
```

Só deve casar o placeholder no docstring do deployer.

## Deploy e execução

São operações separadas, e só a primeira é automatizada aqui. Nenhum script executa bot, e nenhum deve ganhar essa função. Publicar não dispara nada; quem roda é o humano, no Control Room.

Os scripts de leitura (`pull_bots.py`, `download_actions.py`) fazem apenas `GET`. O `deploy_bots.py` escreve, e por padrão roda em dry-run: sem `--apply` não sai nenhuma chamada de escrita.

## Conteúdo baixado

O que vem do Control Room é conteúdo da empresa. `Template/` e `Actions/` podem conter bots de outras áreas, com caminhos e nomes internos. Não republique, não cole em chat, não suba para repositório público.
