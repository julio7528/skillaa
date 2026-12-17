# Arquitetura

## Layout

```
Automations/
  Commons/<Sistema>/   modulos reutilizaveis, um por SISTEMA (Excel, FileSystem, SAP, ...)
  <Area>/<Robo>/       robo de processo: MAIN_<Robo>.json + automation-manifest.json
  Templates/           frameworks de bot capturados do Control Room
```

- Pasta de `Commons` tem nome de **sistema**, nunca de processo. `Commons/Excel` vale; `Commons/FaturamentoExcel` nao.
- Um modulo nao chama outro modulo. Quem compoe e o main.
- O main nao tem XPath, nao tem celula de planilha, nao tem caminho de disco. Ele resolve configuracao, chama filhos por `TaskBot.runTask` e consolida resultado.
- O que um segundo processo poderia reusar vai para `Commons`, mesmo que hoje so um processo chame.

## Main x child

| | Main | Child |
|---|---|---|
| Conhece | o processo | um sistema |
| Contem | configuracao, ordem das chamadas, laco, tratamento final | as acoes daquele sistema |
| Nao contem | acao de UI, de planilha, de arquivo | decisao de processo, chamada a outro modulo |
| Reexecutavel | nao | sim, isoladamente |

## Frameworks

Todo bot nasce de um framework, nunca de um documento vazio. O framework e capturado de um bot real do Control Room e fica em `Automations/Templates/`.

| Framework | Arquivo | Situacao |
|---|---|---|
| Subtask | `Automations/Templates/Subtask.framework.json` | {{FRAMEWORK_SUBTASK}} |
| Main | `Automations/Templates/Main.framework.json` | {{FRAMEWORK_MAIN}} |

Aplicar: `uv run python tools/apply_framework.py Automations --author "{{AUTHOR}}"`. E idempotente.

## Ordem de build

Folhas primeiro, main por ultimo. A ordem esta no `automation-manifest.json` do processo, junto do contrato de entrada e saida de cada bot. O deployer segue essa ordem e amarra o filho no pai por `repository:///`.
