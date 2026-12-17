# Coverage report — action catalog

Generated from `Actions/`, the nodes read out of the ViacomCBS dev Control Room on 2026-11-05, by `tools/build_action_reference.py`. Numbers below were verified by comparing the catalog back against the files on disk, not asserted.

## Inventory

| | Discovered on disk | In the catalog | Covered |
|---|---:|---:|---|
| Packages | 85 | 85 | 100% |
| Package + version pairs | 777 | 777 | 100% |
| Package/version/command combinations | 2931 | 2931 | 100% |
| Distinct commands | 411 | 411 | 100% |
| Usage files read | 17 358 | 17 358 | 100% |
| Unreadable or corrupt files | 0 | — | — |
| Source bots behind those files | 2137 | — | — |

Cross-check against the per-version `_index.json` files: of the 2788 combinations those indexes name, **0** are missing from the catalog. The catalog holds 143 more, from files whose index entry predates the `command` field — the node itself carries `commandName`, so they are catalogued correctly.

## What each combination carries

| | Count | Share |
|---|---:|---|
| With at least one attribute documented | 2837 | 96.8% |
| With no attributes | 94 | 3.2% — actions that genuinely take none (`Clipboard.clearClipboard`, `Loop.loop.commands.break`, …) |
| With a representative example | 2924 | 99.8% |
| Without an example | 7 | 0.2% — `ErrorHandler.try` nodes whose children exceed the 6 KB example budget; the full node is still in `Actions/` |
| Commands existing in more than one version | 189 | version differences computed for each |

Per combination the catalog records: every attribute seen (including nested ones, dotted), the typed-value types and payload keys of each, the enum-looking values observed, the conditional/iterator/exception names nested under it, the `returnTo` forms, the named `returns` keys, whether the node is compound, which branch commands appear, extra node-level fields, how many usages and how many distinct bots it came from, and a shrunken example with a pointer to the full file.

## Version awareness

Each command file carries its own `diferencasEntreVersoes`. For the 189 multi-version commands it holds, the attribute names added and dropped and the enum values added between each consecutive pair of versions. Example — `Recorder.capture`, 5.10.1 → 5.11.0: six attributes appear (`checkboxAction`, `clientAction`, `comboboxAction`, `labelAction`, `passwordtextAction`, `valueCV`) and new values show up on `buttonAction`, `linkAction`, `tableAction`.

`Browser.openbrowser` spans 20 versions, from 2.3.0 to 4.4.4, with `existingWinTab` appearing in 3.0.0 and gone by 3.1.0 — the kind of thing that makes copying a node between versions unsafe.

## What this source cannot give

The catalog is built from **observed usage**, not from a specification. It is the strongest evidence available locally, and it is still silent on:

| Not available | Why |
|---|---|
| The purpose of an action in prose | Nodes carry no description |
| Whether a parameter is required | An attribute absent from every usage may be optional, or simply never used by anyone in this Control Room |
| The full set of allowed enum values | Only values someone actually used are visible |
| Limits, ranges, validation rules | Not expressed in a node |
| Official documentation text | Not present in the repository API |
| Deprecation and migration notes | Not present |
| Actions never used in this Control Room | A package can expose commands nobody has used; those produce no file and cannot appear here |

The last row is the real ceiling on coverage: this is 100% of what was **downloaded**, which is 100% of what is **used**, not 100% of what each package **offers**. `POST /v3/packages/package/list` reports a `commandCount` per package; comparing it with the command count here would quantify the gap, and that comparison has not been run.

Two smaller caveats: the enum extraction keeps any short single-word string, so a few free-text values leak in (`url: google.com`, `sheetName: Titles`) — read `valoresObservados` as "values seen", not "allowed values". And a `UIOBJECT` example is shrunk to its criteria key names; the recorded blob lives only in `Actions/`.

## How to use it

```bash
uv run python tools/action_lookup.py --list
uv run python tools/action_lookup.py Excel_MS OpenSpreadsheet
uv run python tools/action_lookup.py Recorder capture --version 5.11.0-20260916-081602
uv run python tools/action_lookup.py Browser openbrowser --diffs
uv run python tools/action_lookup.py --find spreadsheet
```

The catalog is one file per command, `<Package>/<command>.json`, holding every version of that command plus the differences between consecutive versions. Reading one action costs that action; the largest file, `Recorder/capture.json`, is 360 KB and `index.json` is 164 KB.

## Regenerating

```bash
uv run python tools/download_actions.py <folder_id> --workspace public   # refresh Actions/
uv run python tools/build_action_reference.py                            # rebuild this catalog
```

The catalog is derived data. Edit the generator, never these files.
