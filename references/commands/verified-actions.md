# Verified action serialization

Node shapes taken from a reference bot built in the Bot Editor and read back with `GET /v2/repository/files/{id}/content` (file id `102838501`, Control Room `viacomcbs-dev`, 2026-11-05). Evidence tier: **verified-export**. Field names, enum values and nesting are real; the literal strings (`dsadasd`, `sheet`) are throwaway values the author typed.

Package versions in that export:

| Package | Version | | Package | Version |
|---|---|---|---|---|
| Browser | 4.4.4 | | Excel_MS | 6.23.20 |
| CsvTxt | 2.15.1 | | File | 6.16.2 |
| Database | 5.6.7 | | Folder | 6.13.0 |
| DataTable | 4.18.1 | | If | 3.8.0-20241115-115929 |
| Dictionary | 3.16.2 | | Loop | 3.10.0-20251030-061555 |
| ErrorHandler | 2.13.0-20241115-120032 | | Recorder | 5.11.0-20260916-081602 |
| Excel | 6.23.15 | | Step | 2.7.0, String 5.12.6, Wait 4.15.0 |

Complementary evidence tier **sanitized-catalog** lives in `action-shapes.catalog.json`: 60 actions and 168 variants aggregated from real bots, with attribute shapes, variant discriminators and enum values real but sample values mocked. Use it to learn which fields exist; use this file for exact shapes.

## Variables go in `expression`, never in `string`

A typed value carries a variable reference only through its `expression` key:

```json
{"type": "STRING", "expression": "$iUrl$"}                 ✅
{"type": "FILE",   "expression": "file://$iFolder$\\$iPattern$"}  ✅  literal + variável
{"type": "FILE",   "string": "file://$iFilePath$"}         ❌
```

`string` is a literal. Writing `$iFilePath$` there does not reference the variable: the Bot Editor treats the `$` as text and escapes each one, so the field shows **`$$iFilePath$$`** and the bot would use that text as a path. Seeing a doubled `$` in the editor is the symptom of exactly this mistake.

A single `$` delimits the variable on each side. Concatenation inside one `expression` is attested (`mock$vMock1$mock$vMock2$`), as is index access (`$vMock1[0]$`), inline methods (`$vMock1.Number:toString$`) and system values (`$System:Date$`). It holds for every typed value: `STRING`, `NUMBER`, `FILE`, `WINDOW`, `BOOLEAN`.

## Structural findings

These change how a bot document is built, not just one action:

- **`Step.step` is a grouping node.** It wraps children purely for readability: `packageName: "Step"`, `commandName: "step"`, one attribute `title` (STRING), and a `children` array. Steps nest inside `ErrorHandler.try` children. A generated bot does not need them, but a bot read back from the editor will have them.
- **A UI element is addressable by XPath without recording.** `UIOBJECT.uiObject.criteria` is a map of named criteria, each `{enabled: bool, value: {type, string}}`. The editor enables `DOMXPath` and `HTML ID`; the rest (`HTML Tag`, `UniqueID`, `innerHTML`, `HTML Class`, `Name`, `Index`, coordinates…) come along disabled. So a bot can target `//label[...]/following-sibling::input` by writing `criteria.DOMXPath.enabled = true` with the XPath as its value, instead of capturing with the recorder. `blob`, `controlType` (`TEXTBOX`, `BUTTON`, `LINK`, `LABEL`), `technologyType` (`HTML`), `browserType` (`CHROME`) sit beside `criteria`; `uiObjectWindow` carries the window expression.
- **`returnTo` has two forms.** A plain variable, `{"type": "VARIABLE", "variableName": "tExcelSheetData"}`, and a session, `{"type": "SESSION", "sessionName": {"type": "STRING", "string": "Default"}, "sessionTarget": "LOCAL"}`. Excel's open action returns a session; the read action returns a variable.
- **Sessions are a variable type.** `{"name": "session", "type": "SESSION", "sessionType": "Excel"}`. Actions that use one take an attribute `session` of `{"type": "SESSION", "sessionName": {"type": "STRING", "string": "Default"}}`.
- **Some variables carry `subtype`.** `STRING/UNDEFINED`, `NUMBER/UNDEFINED`, `DICTIONARY/STRING`, `LIST/STRING`. A `TABLE` default value is `{"table": {"schema": [{"type": "STRING"}], "rows": [{"values": [...]}]}}`; a `RECORD` default is `{"record": {"schema": [], "values": []}}`.
- **Browser actions carry a `version` NUMBER attribute** (`"3810"` in this export) alongside `timeoutValue`. It is not the package version.
- **Excel is two different packages.** `Excel` (basic) and `Excel_MS` (advanced) have the same command names with different attribute sets. Resolve which one the Control Room has before generating.

## Browser

```json
{"commandName": "openbrowser", "packageName": "Browser", "disabled": false, "attributes": [
  {"name": "openOption",   "value": {"type": "STRING", "string": "NEW_WIN"}},
  {"name": "browser",      "value": {"type": "STRING", "string": "DEFAULT"}},
  {"name": "url",          "value": {"type": "STRING", "string": "https://rpachallenge.com/"}},
  {"name": "timeoutValue", "value": {"type": "NUMBER", "number": "240"}},
  {"name": "version",      "value": {"type": "NUMBER", "number": "3810"}}]}
```

`Browser.Goback` takes `windowValue` (`WINDOW` with `expression`), `noOfSteps` (NUMBER), `errorThrownForExceedSteps` (BOOLEAN), `timeoutValue`, `version`.

Not in this export: close browser, navigate to URL in an open window. The catalog has only `Browser.openbrowser` too — capture them before using them.

## Recorder — click, type, read text

One command, `Recorder.capture`, discriminated by which `*Action` attribute is present. Shapes from the catalog (42 variants); `uiObject` as described above.

| Intent | Attributes |
|---|---|
| Click a button | `uiObject`, `buttonAction: "LEFTCLICK"`, `advancedWait: "BASIC"`, `wait: 15` |
| Click a link | `uiObject`, `linkAction: "LEFTCLICK"`, `wait`, `advancedWait` |
| Click a textbox | `uiObject`, `textboxAction: "LEFTCLICK"`, `wait`, `advancedWait` |
| Type into a field | `uiObject`, `textboxAction: "SETTEXT"`, `runInBackground`, `typeOfInput: "VALUE"`, `value`, `delay` (20/30/40), `advancedWait`, `wait` |
| Read text | `uiObject`, `labelAction: "GETPROPERTY"`, `runInBackground`, `value`, `wait`, `advancedWait` |

The bare form, with only `uiObject` + `advancedWait` + `wait`, is what the export shows:

```json
{"commandName": "capture", "packageName": "Recorder", "disabled": false, "attributes": [
  {"name": "uiObject", "value": {"type": "UIOBJECT",
      "uiObject": {"blob": "", "controlType": "", "technologyType": "", "browserType": "",
                   "criteria": {}, "isElevated": false},
      "uiObjectWindow": {"type": "WINDOW", "expression": "$wJanela$"}}},
  {"name": "advancedWait", "value": {"type": "STRING", "string": "BASIC"}},
  {"name": "wait",         "value": {"type": "NUMBER", "number": "15"}}]}
```

### Inside `uiObject`: `blob`, `criteria`, `capture`

Survey of a full `Actions/` harvest (4 588 `uiObject` values from real bots, 2026-11-09). Evidence tier: **verified-export** for the shapes, the counts and the mappings below.

A recorded object has three parts, and **none of them holds a picture inside the JSON**:

| Key | What it is |
|---|---|
| `criteria` | Map of criteria, `{enabled, value}` each, 45 to 48 keys on a recorded HTML object. At run time it decides which properties have to match. |
| `blob` | **Base64 of a UTF-8 JSON** describing the captured element. 6 of 4 330 blobs only decode as cp1252, so try utf-8 first and fall back. It is empty on nearly every SAP object (251) and on only 1 HTML object. |
| `capture` | The screenshot, **by reference**: `{thumbnailMetadataPath: "<uuid>.png", screenshotMetadataPath: "<uuid>.png", screenshotRectangle: {x,y,width,height}, thumbnailRectangle: {…}, securelyRecorded: false}`. Present on 4 001 objects. The PNGs are files stored apart from the bot content: `GET /content` does not return them, and the endpoint that uploads them is not verified. |

The `data:image/png;base64` strings found in 6 blobs belong to the page itself (an `<img>` inside a captured `innerHTML`). They are not the Recorder screenshot. Do not mistake the blob for the image.

Decoded blob, `captureVersion` 4100 (the current one, 306 objects; 2500, 2800 and 2900 are also seen):

```json
{"objNode": {
   "uniqueID": "<uuid>", "id": "", "name": "", "value": "", "class": "", "parent": "", "windowTitle": "",
   "path": {"objPath": [{"index": 1}, {"index": -1}]},
   "role": 5, "index": 0, "left": 453, "top": 132, "width": 263, "height": 50, "clickX": 131, "clickY": 25,
   "description": "", "states": "", "defaultAction": "",
   "technology": {"techType": 6, "platformType": 12, "applicationType": 3, "processID": "TA-CBS-CHROME-AGENT",
                  "winHandle": "", "ocrEngine": null, "isSilverlightTechnology": false, "isAdvancedCapture": false},
   "actions": null,
   "properties": [{"name": "DOMXPath", "value": "..."}, {"name": "HTML Tag", "value": "INPUT"}],
   "attributes": [{"name": "UniqueID", "value": "<uuid>"}, {"name": "Role", "value": "TextBox"}],
   "isLinked": false},
 "objParent": null, "objItem": null, "children": [], "items": [],
 "searchCriteria": [7, 61, 80], "error": null, "browserFramework": "undefined", "captureVersion": 4100,
 "isCefWinFormsApplication": false,
 "advanceProperties": {"ancestorElement": "<div><label></label><input></div>", "cssPath": "[]",
                       "advanceXpath": "[\"//label[...]/following::input\", \"...\"]",
                       "precedingText": "User Name", "anchorText": "User Name"}}
```

- `properties` in 4100 lists, in order: `DOMXPath`, `CSS Selector`, `HTML ID`, `HTML Name`, `HTML Alt`, `HTML Tag`, `HTML Class`, `HTML InnerText`, `HTML SourceIndex`, `HTML Href`, `HTML Type`, `HTML Value`, `HTML ClassId`, `HTML Title`, `HTML Height`, `HTML Width`, `HTML TagIndex`, `HTML Top`, `HTML Left`, `HTML HasFrame`, `HTML FrameSrc`, `HTML FrameName`, `HTML FramePath`, `FrameDOMXPath`, `innerHTML`, `outerHTML`, `IsVisible`.
- `attributes`: `UniqueID`, `ID`, `Name`, `Value`, `Class`, `Parent`, `WindowTitle`, `Role`, `Path`, `Index`, `Left`, `Top`, `Width`, `Height`, `ClickX`, `ClickY`, `Description`, `States`, `DefaultAction`.
- `role` by `controlType` (HTML): `TEXTBOX` 5 / `TextBox`, `PASSWORD_TEXT` 5 / `TextBox`, `BUTTON` 1 / `PushButton`, `LINK` 31 / `Link`, `LABEL` 66 / `StaticText` (62 / `Label` in a minority).
- `searchCriteria` is a list of internal ids. `7`, `61` and `80` appear on every HTML object; the rest (`58`, `59`, `63`, `65`, `67`, `69`, `71`, `73`, `74`, `79`, `81`) vary even between objects with the same enabled `criteria`. Their meaning is not mapped: start a generated blob from `[7, 61, 80]` and let `criteria` drive the match.
- `advanceProperties.advanceXpath` is a JSON **string** holding a list of alternative XPaths the recorder computed; `anchorText`/`precedingText` are the label next to the field.

**Sensitive content:** a blob carries `outerHTML`, `innerHTML` and `HTML FrameSrc` verbatim, and a real `FrameSrc` was seen carrying an OAuth token in its query string. Decode blobs locally, never paste them into chat or docs, and write `outerHTML`/`innerHTML`/`FrameSrc` empty when generating one.

Generating a recorder object without recording it: fill `criteria` (one enabled criterion, the rest disabled with real values for reference) and a blob built from the live DOM, in the `captureVersion` of the target Control Room (5900 on `community`). Never point `capture` at a PNG that was not uploaded to that same bot file: upload it first (see "How the Bot Agent writes them" below) and only then write `capture`. Verified 2026-11-09: generated objects built this way imported and showed their images in the Bot Editor.

### What a Bot Editor save does (HAR, Control Room `community`, 2026-11-09)

A HAR of the Bot Editor re-recording one field of a generated bot (Recorder 5.11.0-20260916-081602, Edge) shows:

- **A generated bot imports.** The first save sent our generated Recorders untouched (`blob: ""`, 3 criteria, `uiObjectWindow` from a WINDOW variable) with `hasErrors=false`. The WINDOW variable came back with three extra keys the editor adds: `nameCaseInsensitive: false`, `virtualType: "VIRTUAL_TYPE_NONE"`, `virtualPath: ""`.
- **`captureVersion` there is 5900.** Same top-level and `objNode` keys as 4100. `properties` drops `FrameDOMXPath`; `advanceProperties` adds `additionalProperties`, a string carrying the recorder's own page analysis (`aa_genai_surroundingContext`, with `idStability: "dynamic"`, `idStabilityReason: "shortRandomToken"` for a generated id). Recorded on Edge: `technology.applicationType: 8`, `processID: "msedge"`, against `3` / `"TA-CBS-CHROME-AGENT"` for Chrome.
- **Re-capturing replaces the criteria.** The recorded object came back with 47 criteria and **`DOMXPath` overwritten to `//input[@id='mJyWp']`**, with `HTML ID`, `HTML Name`, `CSS Selector` and `Path` enabled — all pinned to an id the page regenerates every round. Its own `advanceXpath` listed the label-based alternatives, but the default is the brittle one. After any re-capture on a dynamic page, reset `DOMXPath` to the stable XPath and disable `HTML ID`, `HTML Name`, `CSS Selector`, `Path` and `HTML FrameSrc`.
- **The screenshot PNGs never cross the browser.** No request in the HAR uploads them. Before the save that referenced them, `GET /v2/repository/files/{id}/metadata/content?path=<uuid>.png` already returned the PNG (`image/png`, 4 915 bytes). A second HAR taken from the start of a capture confirms it: the only Control Room calls during the capture are that `GET` of the PNG and `POST /v2/userdevices` polling the local Bot Agent (body `{"localhostDeviceId": ...}`, response describing the device, `botAgentVersion` 23.20.31). The **Bot Agent** stores the PNGs on the bot's file directly, which is why a browser HAR never shows the write.

**How the Bot Agent writes them.** Found 2026-11-09 in the agent's own client, `com.automationanywhere.serverrepository.service.impl.ServerRepositoryClientImpl` inside `bot-command-recorder-5.11.0-20260916-081602.jar` (Bot Agent GlobalCache), called from `CRCommunicationService.uploadToRepository` and logged by `CaptureObjectImageService.saveImages` as *"Image file has been saved as Bot's [id=…] metadata"*. It takes two calls per PNG, a screenshot and a thumbnail:

```
POST {cr}/v2/repository/files                      X-Authorization, application/json
{"name": "<random uuid>.png", "metadata": true, "parentFileId": "<bot file id>",
 "contentType": "image/png", "isExpirable": <bool>}
  -> File {id, name, ...}

PUT  {cr}/v2/repository/files/{id from the POST}/content     body: PNG bytes
```

The field names come from the protobuf `FileCreateRequest` builder (`setName`, `setMetadata`, `setParentFileId`, `setContentType`, `setIsExpirable`). The value the agent passes for `isExpirable` is not visible in the class constants; the deployer sends `false`. The returned `name` is what goes in `capture.screenshotMetadataPath` / `thumbnailMetadataPath`. Evidence tier: **verified-deploy** (2026-11-09): `deploy_repository.py` sent exactly these two calls for 14 objects with `isExpirable: false`, wrote `capture` into the content, and every object showed its image in the Bot Editor.

**The PNG survives our deploys.** Verified 2026-11-09: a bot redeployed by the deployer with the `capture` block of an object recorded earlier in the Bot Editor, on the same file id, showed the image again. The PNG belongs to the bot file, not to a content version, and stays as long as the content keeps pointing at it. It does not move with the bot: another file id (recreated bot, another Control Room) needs its own upload. So the local JSON must keep every `capture` once it exists, and the deployer writes it back after uploading.

`tools/deploy_repository.py` does this automatically: for every `uiObject` without `capture` whose `DOMXPath` appears in a `<module>/Screenshots/elementos-mapeados.txt` (written by a Playwright mapping script), it uploads the screenshot and the thumbnail, sets `capture` (`screenshotRectangle` = the element box, `thumbnailRectangle` = the thumbnail size), and saves it into the local JSON. `--no-screenshots` turns it off.
- **The editor declares children explicitly.** Every save is followed by `PUT /v2/repository/files/{id}/dependencies` with body `{"childFileIds": [<ids>]}` (response `"OK"`); empty list for a bot without `runTask`. The deployer relies on the `taskbotFile` URI alone; adding this call after each content `PUT` would mirror the editor.
- The second save went out with `?hasErrors=true`: the editor flagged an error it did not show in the request. Read the bot in the Bot Editor when that happens.

### Typing a credential

Same `Recorder.capture`, with the secret in `valueCV` instead of `value`. 280 occurrences:

| Target | Attributes |
|---|---|
| Ordinary textbox (user name) | `textboxAction: "SETTEXT"`, `runInBackground`, `typeOfInput: "CREDENTIAL"`, `valueCV`, `delay`, `wait`, `advancedWait` |
| Password field (`controlType: "PASSWORD_TEXT"`) | `passwordtextAction: "SETTEXT"`, `runInBackground`, `valueCV`, `delay`, `wait`, `advancedWait` — **no `typeOfInput`** |

`valueCV` takes one of three forms:

```json
{"type": "CREDENTIAL", "credential": {"name": "<credential>", "lockerName": "<locker>", "attributeName": "<attribute>"}}
{"type": "CREDENTIAL", "expression": "$credSenha$"}
{"type": "STRING", "string": "..."}
```

The first is the Credential Vault (202 uses), the second a `CREDENTIAL` variable (38), the third a plain string (42). Generate the vault or variable form only. Never write a literal secret, and take the credential, locker and attribute names from the user; never copy them from another bot. `passwordtextAction` also takes `CLICK` and `DEBUGGERCLICK`, without `valueCV`. `PASSWORD_TEXT` objects are HTML (134) or `MS_ACTIVE_ACCESSIBILITY` (35).

## Wait

```json
{"commandName": "waitForWindow", "packageName": "Wait", "attributes": [
  {"name": "waitType",         "value": {"type": "STRING", "string": "OPEN"}},
  {"name": "window",           "value": {"type": "WINDOW", "expression": "$wJanela$"}},
  {"name": "waitTimeout",      "value": {"type": "NUMBER", "number": "5"}},
  {"name": "isThrowException", "value": {"type": "BOOLEAN", "boolean": true}}]}
```

`waitType` observed: `OPEN`, `CLOSE`.

`Wait.waitForCondition` holds one compound attribute whose `value` is a `CONDITIONAL` and whose nested `attributes` are the condition's own inputs:

```json
{"commandName": "waitForCondition", "packageName": "Wait", "attributes": [
  {"name": "conditionPredicate",
   "value": {"type": "CONDITIONAL", "conditionalName": "capture", "packageName": "Recorder"},
   "attributes": [
     {"name": "uiObject", "value": {"type": "UIOBJECT", "uiObject": {…}}},
     {"name": "advancedWait", "value": {"type": "STRING", "string": "BASIC"}},
     {"name": "wait", "value": {"type": "NUMBER", "number": "15"}}]}]}
```

`conditionalName` observed for Recorder: `capture` (element exists), `captureObjectNotExist`.

## Excel_MS (advanced)

```json
{"commandName": "OpenSpreadsheet", "packageName": "Excel_MS", "attributes": [
  {"name": "excelSourceOption", "value": {"type": "STRING", "string": "desktopfilepath"}},
  {"name": "filePath",          "value": {"type": "FILE",   "string": "file://C:\\path\\file.xlsx"}},
  {"name": "containsHeader",    "value": {"type": "BOOLEAN","boolean": true}},
  {"name": "isSpecificSheet",   "value": {"type": "BOOLEAN","boolean": true}},
  {"name": "sheetName",         "value": {"type": "STRING", "string": "Sheet1"}},
  {"name": "fileAccessMode",    "value": {"type": "STRING", "string": "READ_ONLY"}},
  {"name": "isSecure",          "value": {"type": "BOOLEAN","boolean": false}},
  {"name": "loadAddIns",        "value": {"type": "BOOLEAN","boolean": false}},
  {"name": "excludeHiddenSheets","value":{"type": "BOOLEAN","boolean": false}},
  {"name": "containsChart",     "value": {"type": "BOOLEAN","boolean": false}},
  {"name": "setSensitivity",    "value": {"type": "BOOLEAN","boolean": false}},
  {"name": "disableUpdateLinks","value": {"type": "BOOLEAN","boolean": false}}],
 "returnTo": {"type": "SESSION", "sessionName": {"type": "STRING", "string": "Default"},
              "sessionTarget": "LOCAL"}}
```

`fileAccessMode`: `READ_ONLY`, `EDIT`. A `FILE` value is a `file://` URI string.

```json
{"commandName": "GetMultipleCells", "packageName": "Excel_MS", "attributes": [
  {"name": "loopSelection", "value": {"type": "STRING", "string": "ALL_ROWS"}},
  {"name": "readOption",    "value": {"type": "STRING", "string": "READ_CELL_TEXT"}},
  {"name": "session",       "value": {"type": "SESSION", "sessionName": {"type": "STRING", "string": "Default"}}}],
 "returnTo": {"type": "VARIABLE", "variableName": "tExcelSheetData"}}
```

```json
{"commandName": "CloseSpreadsheet", "packageName": "Excel_MS", "attributes": [
  {"name": "session",               "value": {"type": "SESSION", "sessionName": {"type": "STRING", "string": "Default"}}},
  {"name": "isSave",                "value": {"type": "BOOLEAN", "boolean": true}},
  {"name": "isDisplayErrorEnabled", "value": {"type": "BOOLEAN", "boolean": false}}]}
```

The catalog also lists `Excel_MS.getWorksheetAsDataTable` — a whole sheet into a TABLE in one action, which is what a "read sheet to table" bot wants. Its attribute list is in `action-shapes.catalog.json`; the exact values are not in this export.

## Excel (basic)

Same command names, fewer attributes. `OpenSpreadsheet` takes `filePath`, `containsHeader`, `isSpecificSheet`, `sheetName`, `fileAccessMode`, `isSecure`, and returns `{"type": "VARIABLE", "variableName": "session"}` rather than a SESSION. `GetMultipleCells` takes `loopSelection` and `session`. `CloseSpreadsheet` takes `isSave` and `session`.

## Loop

One command, `loop.commands.start`, with `children` for the body. The iterator is a compound attribute: `value` is the `ITERATOR` (which names the providing package), `attributes` are the iterator's inputs, and `returnTo` is the loop variable.

```json
{"commandName": "loop.commands.start", "packageName": "Loop", "children": [], "attributes": [
  {"name": "loopType", "value": {"type": "STRING", "string": "ITERATOR"}},
  {"name": "iterator",
   "value": {"type": "ITERATOR", "iteratorName": "iteratorTableRow", "packageName": "DataTable"},
   "returnTo": {"type": "VARIABLE", "variableName": "TableRow"},
   "attributes": [
     {"name": "sourceTable", "value": {"type": "VARIABLE", "variableName": "tExcelSheetData"}}]}]}
```

| Iterator | Package | Inputs | Loop variable |
|---|---|---|---|
| `iteratorTableRow` | DataTable | `sourceTable` (VARIABLE) | RECORD |
| `loop.iterators.files` | File | `folderPath` (STRING) | DICTIONARY |
| `loop.iterators.folder` | Folder | `folderPath`, `includeAllSubfolders` (BOOLEAN) | STRING |
| `dictionary.iterators.values` / `dictionary.iterators.keys` | Dictionary | `sourceMap` (VARIABLE) | per subtype |
| `iterators.resultset` | Database | `session` (SESSION) | RECORD |
| `iterators.csvtxt` | CsvTxt | `session` (STRING here) | RECORD |

`loop.commands.break` and `loop.commands.continue` are childless nodes with `attributes: []`, placed inside the loop's `children`.

Not observed: the `WHILE` / counter form of `loopType`. Only `ITERATOR` appears.

## If

`If.if` holds the primary condition in `attributes` and the alternative paths in `branches`, each branch being an `If.elseIf` (with its own condition) or an `If.else` (no attributes). Bodies go in each node's `children`.

```json
{"commandName": "if", "packageName": "If", "children": [], "branches": [ … ], "attributes": [
  {"name": "condition",
   "value": {"type": "CONDITIONAL", "conditionalName": "stringVariable", "packageName": "String"},
   "attributes": [
     {"name": "variable",         "value": {"type": "STRING",  "expression": "$FolderName$"}},
     {"name": "operator",         "value": {"type": "STRING",  "string": "EQ"}},
     {"name": "value",            "value": {"type": "STRING",  "string": "esperado"}},
     {"name": "matchCase",        "value": {"type": "BOOLEAN", "boolean": false}},
     {"name": "isIgnoreCarriage", "value": {"type": "BOOLEAN", "boolean": true}}]}]}
```

Conditionals observed, with their inputs:

| `conditionalName` | `packageName` | Inputs |
|---|---|---|
| `stringVariable` | String | `variable`, `operator` (`EQ`…), `value`, `matchCase`, `isIgnoreCarriage` |
| `tableEmpty` | DataTable | `table` (VARIABLE) |
| `keyExists` | Dictionary | `variable` (VARIABLE), `key` (STRING) |
| `fileExists` | File | `sourceFilePath` (FILE), `waitTimeout` (NUMBER) |
| `capture` / `captureObjectNotExist` | Recorder | `uiObject`, `advancedWait`, `wait` |

An `else` branch is `{"commandName": "else", "packageName": "If", "children": [], "disabled": false}` — no `attributes` key at all.

## ErrorHandler

```json
{"commandName": "try", "packageName": "ErrorHandler", "children": [ … ], "branches": [
  {"commandName": "catch", "packageName": "ErrorHandler", "children": [], "attributes": [
    {"name": "exceptionType",
     "value": {"type": "EXCEPTION", "exceptionName": "BotException", "packageName": "ErrorHandler"}}]}]}
```

`try` itself has no `attributes`. The catalog also lists `ErrorHandler.finally` and `ErrorHandler.throw`; `finally` appears as a further branch.

## A node returns through `returns`, beside `returnTo`

`ErrorHandler.catch` maps what it produces with a `returns` object keyed by the output's own name, sitting at node level next to `attributes`:

```json
{"commandName": "catch", "packageName": "ErrorHandler",
 "attributes": [{"name": "exceptionType", "value": {"type": "EXCEPTION", "exceptionName": "BotException", "packageName": "ErrorHandler"}},
                {"name": "continueOnError", "value": {"type": "BOOLEAN", "boolean": false}}],
 "returns": {"errorMessage":    {"type": "VARIABLE", "variableName": "sErrorMessage"},
             "errorLineNumber": {"type": "VARIABLE", "variableName": "nErrorLineNumber"}}}
```

So an action with **one** output uses `returnTo`, and an action with **several named** outputs uses `returns`. That is the shape to try first for the open question of mapping a child bot's outputs back into a parent's variables: `TaskBot.runTask` has several named outputs, the catalogue lists `returnTo` among its extra keys, and `returns` is the attested plural form. **Not yet verified for `runTask`** — capture a reference bot whose Run action assigns child outputs to variables before relying on it.

## Framework actions

`Step.step` groups children under a `title` attribute and carries no behaviour. `LogToFile.logToServer` writes to the Control Room log:

```json
{"commandName": "logToServer", "packageName": "LogToFile", "attributes": [
  {"name": "textToLog",  "value": {"type": "STRING", "expression": "$sExceptionMessage$"}},
  {"name": "variables",  "value": {"type": "VARIABLEMAP", "variableMapNames": ["serrormessage", "nerrorlinenumber"]}},
  {"name": "tags",       "value": {"type": "STRING", "string": ""}},
  {"name": "logLevel",   "value": {"type": "STRING", "string": "Error"}}]}
```

`logLevel` observed: `Info`, `Error`. `VARIABLEMAP` names are **lowercased** in `variableMapNames`, whatever the variable's declared casing.

## RPA Challenge bots: what is proven (2026-11-09)

The `Webinar/RpaChallengeClaude` tree (5 commons, 3 subtasks, config, main) was generated, deployed with `deploy_repository.py` to the `community` Control Room and opened in the Bot Editor. "Imported" below means it was accepted and shows correctly in the editor; **nothing here has been executed yet**.

| Need | Status |
|---|---|
| Click / type / read by XPath | **Imported.** Generated Recorder objects: `criteria` with only `DOMXPath` enabled (the rest disabled with real DOM values), a `captureVersion` 5900 `blob` built from the live DOM, and `capture` with uploaded PNGs. Build them with `tools/recorder_object.py` |
| Recorder screenshot | **Verified.** Upload with `POST /v2/repository/files` (`metadata: true`) + `PUT …/{id}/content`, every object showed its image in the Bot Editor. Read with `GET /v2/repository/files/{id}/metadata/content?path=<png>` |
| WINDOW variable for `uiObjectWindow` | **Imported.** Declared with `readOnly: true` and a `window` default (`name: "Rpa Challenge*"`, Chrome path, class `Chrome_WidgetWin_1`); the editor adds `nameCaseInsensitive`, `virtualType`, `virtualPath` on save |
| Close browser | `Browser.close` is in the generated catalog (4.4.4: `whatToClose` `Tab`/`Window`, `tabValue`/`tabWindowValue` WINDOW, `timeoutValue`, `version`). Not used in these bots: the framework's taskkill closes the browser |
| Download a file through the browser | rpachallenge.com answers **403** to non-browser HTTP clients, so `File.downloadTo` / `Browser.downloadFile` are the wrong tool there. Pattern used: delete an old file in the downloads folder (`If fileExists` → `File.deleteFiles`), click the link (`Recorder linkAction LEFTCLICK`), wait with `If fileExists` + `waitTimeout`, then `File.copyFiles` to the run folder. Imported |
| Read a sheet into a TABLE in one action | `Excel_MS.OpenSpreadsheet` → `getWorksheetAsDataTable` (`sheetSelection: ActiveWorksheet`, `containsHeader: true`, `readOption: READ_CELL_TEXT`) → `CloseSpreadsheet`. Imported. Read columns by index (`$recLinha[0]$`): challenge.xlsx ships the header `Last Name ` with a trailing space |
| Loop with a counter | `loop.iterators.times` (package `Loop`, input `times` NUMBER, `returnTo` the counter) is in the catalog and was imported. Retry = `times` loop with a try/catch inside and `loop.commands.break` on success |
| Child bot output back into a parent variable | **Known from the framework export:** `runTask` carries `"returnTo": {"type": "DICTIONARY", "dictionary": [{"key": "<child output var>", "value": {"type": "VARIABLE", "variableName": "<parent var>"}}]}` at node level. Used for the TABLE and STRING outputs here; imported |
| Wait for a file to stop growing | `File.fileExists` conditional only; no size/attribute action observed |
