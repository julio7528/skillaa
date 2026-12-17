# Modular repository conventions

Layout and naming conventions confirmed in use for this user's Automation 360 repositories. These are workspace conventions, not vendor requirements: they shape the files this skill generates, never the serialization contract.

## Folder layout

```
Automations/
├── README.md                     index + architecture rules
├── Commons/                      reusable modules, one folder per SYSTEM
│   ├── <SystemName>/             e.g. RpaChallenge, Excel, FileSystem, SAP
│   │   ├── README.md
│   │   └── <PREFIX>_<Action>.json
└── <Area>/                       process robots, e.g. Demo, Financeiro
    └── <RobotName>/
        ├── README.md
        ├── MAIN_<RobotName>.json
        └── automation-manifest.json
```

Rules that follow from the layout:

- A `Commons` folder is named after the **system**, never after the process. `Commons/Excel` is valid; `Commons/FaturamentoExcel` is not.
- A module never calls another module. Composition happens only in the main bot.
- The main bot holds no XPath, no worksheet coordinate, no disk path. It resolves configuration, calls children through `TaskBot.runTask`, and consolidates the result.
- Anything a second process could reuse belongs in `Commons`, even when the first process is the only caller today.

## Naming

| Element | Convention | Example |
|---|---|---|
| Module bot | `<MODULEPREFIX>_<Action>` | `RPA_FillFormRow`, `XLS_ReadSheetToTable`, `FS_WaitForFile` |
| Main bot | `MAIN_<RobotName>` | `MAIN_RpaChallengeDemo` |
| Child input variable | `i<Name>` | `iFilePath`, `iTimeoutSeconds` |
| Child output variable | `o<Name>` | `oTable`, `oFound` |
| Main configuration input | `vConfig_<Name>` | `vConfig_DownloadFolder` |
| Main result output | `vResult_<Name>` | `vResult_Success` |
| Main internal bus variable | `v<Name>` | `vBrowserWindow`, `vRecord` |

The `i`/`o` prefix is documentation, not enforcement. The authoritative direction is still the `input`/`output` booleans in the child's own `variables` array, and the parent's `taskbotInput.dictionary` must be typed from the child's declaration, never from the parent variable's name.

## README per folder

Every `Commons/<System>` folder and every process folder carries a `README.md` acting as a summary table of its tasks:

| Section | Content |
|---|---|
| Header | What system or process the folder covers, and what it explicitly does not do |
| Task summary table | One row per bot: name, one-line purpose, inputs with types, outputs with types |
| Module rules | Invariants a future bot in this folder must respect (close the file, idempotent close, no fixed `Delay`) |
| Selectors / data contract | XPath table or column mapping, when the module touches a UI or a file format |
| File status | Which parts are serialized and which still need an export |

The root `Automations/README.md` carries the tree, the architecture rules, and an index linking each folder README.

Keep the tables macro-level. The detailed per-variable description already lives in the bot JSON's `variables[].description`; the README exists so a reader picks the right bot without opening nine files.

## Design-only deliverable

When the action catalogue cannot prove a `commandName`, generate the bot anyway at the level that *is* provable, and mark the gap instead of filling it:

- Root shape complete: `triggers`, `nodes`, `variables`, `packages`, `properties`, `workItemTemplateName`, with `properties` copied from a compatible baseline export.
- `variables` complete: every input and output declared with type, direction, description, and default. This is design work, not inference, so it ships finished.
- `nodes` left as `[]` where the actions are unproven. An empty array is honest; a node with a guessed `commandName` is not.
- Unknown scalars written as an explicit loud placeholder, e.g. `"version": "REPLACE_WITH_CONTROL_ROOM_PACKAGE_VERSION"`, never a plausible-looking invented value.
- `automation-manifest.json` carries `"status": "DESIGN_ONLY"` and a `warning` field naming exactly what was not serialized.
- Each folder README ends with a "what is missing" table so the gap travels with the files rather than only with the chat message.

A design-only package is a useful deliverable: the contracts, the dependency graph, the build order, and the main's call edges are all reviewable and all survive into the final bot. Do not withhold it waiting for the export.

## What was provable in practice

On a build with no Control Room export available, exactly one action serialized with evidence: `TaskBot.runTask`, from the sample-derived signature in `references/commands/taskbot.md`. Browser, Excel, File/Folder, Loop, and Error Handler had documentation of behaviour but no published serialization, so their nodes stayed empty. Expect this ratio again: the orchestration layer is buildable from the skill alone; the action layer is not.
