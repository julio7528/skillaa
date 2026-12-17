# Action catalog (generated)

Um arquivo por comando, em `<Pacote>/<comando>.json`, com **todas as versoes daquele comando** dentro e as diferencas entre elas. Destilado de `Actions/`, os nos reais lidos do Control Room. Gerado por `tools/build_action_reference.py` — nao editar a mao.

| | |
|---|---:|
| Pacotes | 85 |
| Arquivos de comando | 458 |
| Versoes (pacote+versao) | 777 |
| Combinacoes pacote/versao/comando | 2931 |
| Arquivos de uso lidos | 17358 |
| Comandos que mudam entre versoes | 189 |

## Como consultar

```bash
uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet
uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet --version 6.19.1
uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet --diffs
uv run python tools/action_lookup.py --find spreadsheet
```

Ou abra o arquivo direto: `Excel_MS/OpenSpreadsheet.json` tem `porVersao` com cada versao e `diferencasEntreVersoes` com o que entra e sai de uma para a outra. `index.json` lista pacotes, comandos e em que versoes cada um aparece.

## Limites desta fonte

E uso observado, nao especificacao. Um atributo que nunca apareceu pode ser opcional ou so nao ter sido usado. Proposito da acao, obrigatoriedade de cada parametro, limites e documentacao oficial nao estao nos dados e nao foram inventados. `valoresObservados` quer dizer visto, nao permitido.

## Pacotes

| Pacote | Comandos | Versoes | Usos |
|---|---:|---:|---:|
| `ActiveDirectory` | 11 | 1 | 88 |
| `Application` | 1 | 15 | 643 |
| `Base64Conversion` | 2 | 1 | 56 |
| `Boolean` | 2 | 15 | 3454 |
| `Browser` | 8 | 22 | 749 |
| `Clipboard` | 3 | 7 | 98 |
| `Comment` | 1 | 14 | 25230 |
| `Credential` | 1 | 3 | 16 |
| `CsvTxt` | 3 | 13 | 363 |
| `DLL` | 3 | 14 | 1765 |
| `DataTable` | 16 | 20 | 4608 |
| `Database` | 8 | 23 | 2722 |
| `Datetime` | 8 | 16 | 8398 |
| `Delay` | 1 | 15 | 19142 |
| `Dictionary` | 5 | 15 | 1716 |
| `Document-Extraction` | 2 | 1 | 4 |
| `Email` | 17 | 30 | 3589 |
| `ErrorHandler` | 2 | 14 | 8842 |
| `Excel` | 11 | 15 | 971 |
| `Excel_MS` | 46 | 28 | 14738 |
| `File` | 9 | 22 | 2665 |
| `FileFolderAttributes` | 2 | 1 | 14 |
| `Folder` | 7 | 20 | 3572 |
| `Forms` | 8 | 5 | 79 |
| `Ftp` | 8 | 4 | 78 |
| `GenAIPrompt` | 1 | 1 | 2 |
| `GenAIRAGGooglePackage` | 7 | 1 | 14 |
| `GenAIRAGPackageMain` | 5 | 1 | 12 |
| `GenerativeAI` | 7 | 7 | 314 |
| `Google Sheets v1` | 8 | 1 | 69 |
| `HTMLParser` | 3 | 1 | 29 |
| `HTTPFileRequest` | 2 | 1 | 9 |
| `IQ Bot` | 2 | 1 | 5 |
| `IQ Bot Pre-processor` | 2 | 1 | 5 |
| `If` | 1 | 14 | 25602 |
| `ImageRecognition` | 2 | 7 | 60 |
| `JSON Deserializer` | 2 | 1 | 175 |
| `JSONHandler` | 2 | 1 | 2 |
| `JSONParser` | 2 | 1 | 26 |
| `JavaScript` | 3 | 10 | 87 |
| `Json` | 7 | 6 | 1964 |
| `Keystrokes` | 1 | 18 | 5112 |
| `LegacyAutomation` | 2 | 3 | 39 |
| `List` | 9 | 15 | 3395 |
| `LogToFile` | 3 | 15 | 12147 |
| `Loop` | 3 | 16 | 11406 |
| `ML - Microsoft Speech` | 1 | 1 | 3 |
| `MSWordPackage` | 4 | 1 | 94 |
| `Math` | 1 | 1 | 996 |
| `MessageBox` | 1 | 14 | 7198 |
| `Mouse` | 3 | 12 | 403 |
| `Number` | 5 | 17 | 6432 |
| `NumberUtils` | 1 | 1 | 6 |
| `OCR` | 3 | 4 | 23 |
| `Office 365 Calendar` | 2 | 1 | 4 |
| `Office 365 OneDrive` | 1 | 1 | 2 |
| `PDF` | 6 | 10 | 81 |
| `PDFUtils` | 3 | 3 | 14 |
| `PPT Package` | 2 | 1 | 88 |
| `Paramount360` | 32 | 1 | 98 |
| `Printer` | 1 | 2 | 4 |
| `Prompt` | 4 | 6 | 47 |
| `Python` | 4 | 4 | 627 |
| `Record` | 4 | 3 | 183 |
| `Recorder` | 1 | 43 | 19212 |
| `Rest` | 5 | 18 | 1490 |
| `SAP` | 14 | 11 | 2495 |
| `Salesforce` | 9 | 4 | 190 |
| `Screen` | 3 | 13 | 937 |
| `ServiceNow` | 9 | 7 | 517 |
| `SharePoint` | 10 | 7 | 609 |
| `Slack` | 6 | 1 | 70 |
| `Step` | 1 | 15 | 23363 |
| `String` | 17 | 19 | 53134 |
| `System` | 2 | 16 | 771 |
| `TaskBot` | 3 | 15 | 14517 |
| `TextFile` | 2 | 6 | 102 |
| `TriggerLoop` | 2 | 3 | 11 |
| `Utils` | 2 | 1 | 12 |
| `VBScript` | 3 | 11 | 1248 |
| `WLM` | 1 | 4 | 41 |
| `Wait` | 4 | 15 | 2777 |
| `Window` | 9 | 15 | 2596 |
| `XML` | 11 | 12 | 1176 |
| `msword` | 7 | 2 | 29 |
