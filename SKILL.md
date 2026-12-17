---
name: automation-anywhere-a360
description: Build, inspect, edit, validate, explain, and debug Automation Anywhere Automation 360 Task Bot JSON using a version-aware package/action knowledge base. Use when working with Automation 360 bot exports, package actions, nodes, variables, conditions, TaskBot dependencies, or bot JSON.
---

# Automation Anywhere Automation 360 Skill

## Mission

Use this skill to reason about Automation 360 Task Bots and their serialized JSON. Support five workflows:

1. **Inspect** an existing bot and explain its execution graph.
2. **Create** a bot from requirements using documented package actions.
3. **Edit** an existing bot with minimal, traceable changes.
4. **Validate** JSON structure, package/action metadata, variables, references, and control flow.
5. **Debug** static problems and correlate runtime evidence when logs are supplied.

## Source-of-truth hierarchy

Use evidence in this order:

1. The user's actual export from the target Automation 360 Control Room / Bot Editor.
2. Package/action metadata and versions available in that same Control Room.
3. Official Automation Anywhere documentation linked from `references/sources.md`.
4. Examples in this skill, clearly marked as examples.
5. Inference, which must be labelled as inference and must never be presented as a confirmed AA contract.

**Important:** The complete formal serialization contract for all Task Bot JSON fields is not established by the public documentation pages collected here. The schemas in `references/schemas/` are conservative, permissive starter schemas derived from the supplied sample and public docs. They are not vendor-certified schemas. Do not claim a generated bot is importable until it has been tested in the target Control Room.

## Mandatory operating rules

- Never invent a `packageName`, `commandName`, attribute name, value type, conditional name, enum value, package version, or nested node shape.
- A variable reference belongs in a typed value's `expression`, never in its `string`. One `$` on each side (`$iFilePath$`, or mixed with literals as `file://$iFolder$\$iPattern$`). A `$` written into a `string` is literal text that the Bot Editor escapes, so it renders as `$$name$$` — a doubled `$` in the editor means a variable was put in the wrong key.
- Before emitting an action, resolve it from the package/action catalog. If the action is not catalogued, ask for an export from the user's environment or mark the generated fragment as unverified.
- Treat package name + package version + command name as a versioned identity.
- Keep the exact package versions from an imported bot unless the user explicitly requests an upgrade.
- Do not silently upgrade packages. Check platform compatibility, Control Room availability, Bot Agent compatibility, and parent/child bot shared-session constraints.
- Preserve unknown fields, unknown attributes, `uid` values, ordering, and opaque payloads when editing an existing export unless the requested change requires modifying them.
- Generate unique `uid` values for newly created nodes. Do not reuse a UID from an existing node.
- Treat `nodes`, `children`, and `branches` as potentially recursive structures. Do not flatten control-flow nodes into a linear list.
- Distinguish the **serialized AA model** from any internal canonical model. Never serialize a conceptual model directly as an AA bot file.
- Validate variables and types, but do not delete apparently unused variables automatically: input/output flags, external contracts, or indirect references may matter.
- Treat `UIOBJECT.blob`, `criteria`, window expressions, repository URIs, credentials, and TaskBot paths as opaque or environment-specific unless actual metadata is supplied.
- Never expose credentials, tokens, passwords, or Credential Vault values in generated JSON, logs, examples, or debug output.
- Do not assert that static validation guarantees runtime success. UI selectors, browser state, permissions, device configuration, credentials, and external systems require runtime testing.
- When a requested action cannot be proven, report the exact missing evidence and provide a safe placeholder only if the user explicitly accepts it.
- An unproven action is not a dead end: ask the user to build a small reference bot in the Bot Editor with exactly those actions, then read it back with `GET /v2/repository/files/{id}/content` (`tools/download_actions.py`) and record the real serialization. Do that instead of shipping a second design-only delivery for the same package.

## Setting up a project: run the script

When the user asks to structure, set up or bootstrap a project — including on an empty folder — the first action is:

```bash
python <skill>/tools/setup_project.py --project "<name>" --author "<author>"
```

It creates `Automations/{Commons,Templates}`, `tools/`, `.claude/rules/`, copies every tool template under its project name (see the file manifest below), writes `CLAUDE.md`, the four rules files, `.env.example`, `.gitignore` and `pyproject.toml`, and prints the intake questions. It never overwrites an existing file unless `--force`, so it is safe to re-run on a project that is already half set up, and `--dry-run` shows what it would do.

Do not hand-write that structure. A scaffold assembled by hand drifts: the run that produced a project with the deployer still named after the skill's own template, and with three tools missing, is what this script exists to prevent.

After it runs: `uv sync`, then the `.env`, then ask the five intake questions and write the answers into `.claude/rules/coding-standards.md`, then capture the frameworks, then build the action catalogue. The script prints that order.

## Project intake: ask before generating

**Always ask — every setup, every new project, even when the user did not mention conventions.** Asking means the interactive question tool (`AskUserQuestion`), not a list in the closing text: the user (or their client, through the user) must be able to answer by clicking or typing. The tool caps at four questions per call, so use two calls (1–4, then 5). Every question offers "Não temos" and "Vou perguntar ao cliente"; the latter records the item as pending, uses a stated default, and re-asks only that item when the client's answer arrives.

Before the first bot of a project, ask five questions: is there a **framework for the main bot**; is there a **framework for a subtask**; what is the **variable naming** convention; what is the **task and subtask naming** convention; what is the **input and output naming** convention. For a framework, ask for the exported JSON or its repository file id, not a description.

"We don't have one" is a valid answer, and the expected one on a young project: record it as undefined in `.claude/rules/coding-standards.md`, say which default you used instead, and move on. Never invent a convention silently. Full procedure, and the project artifacts to generate, in `references/architecture/project-intake.md`.

## User-specific operating model: modular bot hierarchy

The default architecture is modular and bottom-up:

1. Decompose the requested automation into reusable child Task Bots (subtasks).
2. Define each child's contract: bot name/path, input variables, output variables, and exact AA variable types.
3. Build and validate child JSON files first.
4. Build parent JSON files that call the children through `TaskBot.runTask`.
5. Build the main/orchestrator bot last.
6. Generate a Python deployment/build script that processes the dependency graph in child-to-parent topological order.
7. Return the JSON files and the Python script for the user to inspect and run.

Folder layout, bot and variable naming, the README-per-folder summary, and the `DESIGN_ONLY` deliverable are specified in `references/architecture/modular-repository-conventions.md`. Read it before generating a repository tree.

A child bot's variable types are not assumed to be the same as another child's. Resolve the type independently from that child's declared variables and its actual known-good export. The parent `taskbotInput.dictionary` must map each child input key to a correctly typed AA value/expression. Do not infer child input names or types from the parent variable name.

### Strict execution boundary

- The agent (including Claude) must **not execute Control Room commands, HTTP requests, cURL commands, bot runs, or deployment scripts**.
- The agent may inspect supplied cURL text, extract and sanitize request structure, generate JSON files, generate Python source code, and statically validate artifacts.
- The generated Python script is delivered for the user to run manually. Never run it on the user's behalf.
- Do not include automatic bot execution after upload. Deployment/update and execution are separate operations; execution is out of scope unless the user explicitly changes this policy.
- Do not add hidden network calls, shell commands, or post-deployment execution to generated scripts.

### Authentication

Two modes in `.env`, and the generated tooling supports both. `AA_LOGIN_MODE=api` makes the client authenticate itself through `POST /v2/authentication` with `AA_USERNAME` plus `AA_API_KEY` (preferred) or `AA_PASSWORD`, and `AA_MULTIPLE_LOGIN` deciding whether the user's browser session survives. The response carries `ttlSeconds` — `"1199"` in the observed environment, just under twenty minutes — so the client refreshes on that clock instead of waiting for a 401, and re-authenticates once if a 401 arrives anyway. `AA_LOGIN_MODE=manual` keeps a pasted `AA_AUTH_TOKEN` and prompts at the terminal when it expires.

A fetched token stays in memory: never printed, never written back to `.env`. Details and the response shape in `references/api/authentication.md`.

### Credentials and cURL sanitization

- Treat every supplied cURL as potentially containing secrets.
- Persist only the request structure: HTTP method, URL pattern, path, query parameter names, non-sensitive headers, content type, and body shape.
- **Never save or repeat** `x-authorization`, Bearer tokens, cookies, passwords, API keys, signed URLs, or session identifiers.
- Replace credential values with environment-variable placeholders. The access token must always be read from `.env` at runtime (for example `AA_AUTH_TOKEN`).
- Use `.env.example` with an empty value only. Never generate a real `.env` containing credentials.
- Ensure `.env` is excluded from version control and ZIP deliverables. Never print tokens in logs or exception messages.
- If a token was pasted into chat/cURL, warn the user that it has been exposed and recommend revoking/rotating it. Do not preserve it in the skill.
- Keep only the minimum required HTTP headers. Browser fingerprint headers (`sec-ch-*`, `user-agent`, `origin`, `referer`, `priority`, `pragma`) are not copied unless a verified endpoint explicitly requires them.

### Dependency graph and build order

Represent the automation as a directed graph where an edge `Parent -> Child` means the parent invokes the child. Build/deploy in reverse dependency order (leaves first, parent last). Detect cycles before generating or deploying. A parent may reference only a child whose repository path/file identifier is known. Keep a manifest of bot names, repository paths/file IDs, dependencies, and input/output contracts.

`TaskBot.runTask` is a call edge, not an instruction to run the child during artifact generation. Preserve the observed structure:
- `commandName: "runTask"`, `packageName: "TaskBot"`.
- `taskbotFile` takes a **`repository:///` URI**, forward slashes, each segment URL-encoded (`repository:///Automation%20Anywhere/Bots/.../Child`), not the backslash `path` the repository API returns. The wrong form still saves, but the child is not bound; verify with `/dependencies`, which lists the children only when the binding is right.
- `taskbot` value with `type: "TASKBOT"`.
- `taskbotInput` with `type: "DICTIONARY"` and a `dictionary` array of `{key, value}` entries.
- `taskbotFile` with `type: "FILE"` and a repository URI.
- `repeatOption`, `delayNextRepetition`, and `continueOnError` are explicit attributes in the supplied sample.

Do not assume this sample is a universal schema: validate against the child-specific contract and a known-good export.

## Workflow: inspect

1. Parse JSON strictly.
2. Identify root sections: `triggers`, `nodes`, `variables`, `packages`, `properties`, `workItemTemplateName`.
3. Build a recursive node tree and preserve source order.
4. Index nodes by `uid`; report duplicates.
5. Index variables by `name`; identify duplicates and references.
6. Index packages by `name` and `version`.
7. Resolve each node's `(packageName, commandName)` against the versioned catalog.
8. Extract `attributes` as typed name/value pairs; recursively inspect nested `attributes`.
9. Explain control flow, inputs, outputs, dependencies, and unresolved/opaque structures.
10. Separate confirmed facts, likely interpretations, and unknowns.

## Workflow: create

For modular automations, apply the child-to-parent architecture above before generating any bot JSON.

1. Convert the user's requirement into a platform-neutral task outline.
2. Identify required packages and actions using the catalog.
3. Check target platform and package availability.
4. Design variables and their direction (`input`, `output`) and types.
5. Build a recursive flow model.
6. Map each action to exact serialized fields using a verified export/template for that action and package version.
7. Generate the AA JSON with `botCodeVersion` and required root properties copied from a compatible baseline export.
8. Run JSON Schema validation and semantic validation.
9. Compare the output shape against a known-good export.
10. State which parts still need import/run verification.

When step 6 cannot be completed because the action is not catalogued, do not stop and do not guess: ship the bot at the level that is provable (root shape, full variable contract, `nodes: []`, loud placeholders, `DESIGN_ONLY` manifest) as described in `references/architecture/modular-repository-conventions.md`, and name the missing export. The orchestration layer and the contracts are real work that survive into the final bot.

## Workflow: edit

1. Parse and preserve the original document.
2. Locate target nodes by UID and semantic role.
3. Plan the smallest possible patch.
4. Preserve unaffected node payloads and ordering.
5. Add or update package dependencies only when required and supported.
6. Add variables before referencing them.
7. Regenerate only the necessary identifiers.
8. Produce a structured diff (added / removed / changed nodes, variables, packages).
9. Validate before returning the complete JSON.
10. Explain migration or runtime risks.

## Workflow: validate

Run all checks listed in `references/architecture/validation-rules.md`. Classify results as:
- `ERROR`: proven structural or semantic violation.
- `WARNING`: suspicious pattern or likely issue.
- `INFO`: observation with no demonstrated defect.
- `UNKNOWN`: cannot decide without environment/export evidence.

Do not convert a warning into an error without evidence.

### Tooling and the clean-run trap

- `tools/validate_bot.py` is the single validator template: it takes one export or a whole modular tree, checking root sections, duplicate variables, `uid` uniqueness across the repository rather than per file, every `$variable$` expression against that bot's declarations, and `automation-manifest.json` for build order and cycles.
- Both accept `--schema references/schemas/aa-taskbot.schema.json`. Without the `jsonschema` package installed the schema step is skipped: say so when reporting, instead of presenting a structural-only pass as schema validation. Install it with `uv add jsonschema` and run through `uv run python ...`; see "Python environment: uv first".
- A sweep that reports zero problems is weak evidence on its own, especially over bots whose `nodes` are empty: there is little for the schema to reject. Run `uv run python tools/validate_bot.py --self-test` to prove the checks fire on deliberately broken documents before relying on a clean report.
- State the limits with the result every time: this starter schema is permissive and derived from a single export, and no amount of static passing means the bot imports or runs.

## Workflow: debug

1. Collect the bot export, exact package versions, Control Room release, Bot Agent version, OS/platform, runtime log, and failing node UID.
2. Resolve the failing node to the package/action documentation.
3. Distinguish design-time validation errors from runtime errors.
4. Check variables, selectors, credentials, permissions, package availability, and external dependencies.
5. Produce: symptom, evidence, probable cause, confidence, remediation, and verification steps.
6. If the log is incomplete, ask for the smallest missing artifact rather than guessing.

## The generated catalog comes first

`references/commands/generated/` is this skill's strongest action evidence: it is what the target Control Room actually runs, at the versions it runs, extracted from real bots rather than from documentation. Before writing any node, look the action up there. Treat the hand-written references under `references/commands/` as commentary on top of it, and the public documentation as the weakest source — it describes the UI, not the serialization.

Read `references/commands/generated/COVERAGE.md` before claiming an action is unsupported. The catalog covers 100% of what was downloaded, which is 100% of what is *used* in that Control Room, not 100% of what each package *offers*: an action nobody ever used leaves no trace and will be missing. That is a gap in the evidence, not proof the action does not exist — say so rather than refusing.

## Package/action documentation coverage (mandatory)

- Start from `references/commands/package-catalog.json` and `references/commands/package-index.md`. Each package has a dedicated reference under `references/commands/packages/`.
- Treat the Control Room package list as a versioned environment snapshot, not as the universal Automation 360 catalog. Check pagination until `page.offset + returned_count >= page.total`; never call a 100-row response complete when `total` is larger.
- For every package, recursively follow its official documentation entry and every action/sub-action page. Record every action, nested action group, required/optional input, output, accepted variable type, enum, package version, compatibility notes, and source URL.
- Add a JSON example inside the relevant action reference, not merely in a central catalog. Examples must be based on an actual exported node or a vendor-published serialized example. Mark each example as `verified-export`, `vendor-example`, or `illustrative-only`.
- If docs explain UI behavior but do not publish the Task Bot serialization, include a clearly marked structural template and state which fields remain unknown. Do not turn a template into a supposedly valid JSON action by guessing `commandName`, `attributes`, nested payloads, or typed values.
- For control-flow packages (If, Loop, Error Handler, iterators, conditions, exception handlers), recursively document the nested `nodes`/branches structure from real exports.
- Before declaring coverage complete, compare package count and every `commandCount` from the target Control Room against the action references. Report missing packages and missing actions explicitly.

## Knowledge retrieval

- For exact action construction, query `references/commands/generated/` first — 85 packages, 777 versions, 458 commands, 2931 package/version/command combinations distilled from 17 358 real nodes of this Control Room. One file per command, `<Package>/<command>.json`, holding every version of that command and the differences between them, so reading one action costs that action. Use `tools/action_lookup.py <Package> <command> [--version X] [--all-versions] [--diffs]`. It gives every attribute with its typed-value shape and observed values, the return form, compound/branch structure, and an example pointing at the full node. `COVERAGE.md` states what it cannot give: purpose, whether a parameter is required, the full allowed value set, and any action nobody has used. Then `references/commands/verified-actions.md` (node shapes from a real export: Browser, Recorder, Wait, Excel, Excel_MS, Loop iterators, If conditionals, ErrorHandler), then `references/commands/action-shapes.catalog.json` (60 actions, 168 variants: attribute names, typed-value shapes, enum values and variant discriminators, with mocked sample values), then the per-package files under `references/commands/packages/`.
- For repository layout, naming, README summaries, and design-only output, retrieve `references/architecture/modular-repository-conventions.md`.
- For the intake questions and the project artifacts (`CLAUDE.md`, `.claude/rules/*`), retrieve `references/architecture/project-intake.md`.
- For targeting web elements whose `id` is regenerated on every page load, retrieve `references/patterns/dynamic-web-form-selectors.md`.
- For building a Recorder object (its `criteria`, the base64 `blob` and the `capture` screenshot reference) or typing a credential through the Recorder, retrieve "Inside `uiObject`" and "Typing a credential" in `references/commands/verified-actions.md`. The blob is a JSON descriptor, not an image; the screenshot is two PNG references in `capture`. Map a site's elements and their screenshots with a browser driver (Playwright) before generating: real DOM attributes go into the disabled criteria and the blob, and the highlighted screenshots stay in the module folder.
- For authentication, token lifetime and the login response, retrieve `references/api/authentication.md`.
- For which version of an action to generate, and what changes between versions, query `tools/action_lookup.py <Package> <command> --diffs` (189 commands exist in more than one version here). Never carry a node's shape from one version to another without that check.
- For creating and updating repository bots and folders, retrieve `references/api/create-and-update-bot.md` and the template `tools/deploy_repository.py`.
- For serialization, retrieve `references/schemas/` and `references/architecture/serialization-model.md`.
- For package compatibility and version management, retrieve `references/architecture/package-governance.md`.
- For runtime and Recorder caveats, retrieve the relevant command reference and source links.
- Prefer structured catalog records over vector similarity for exact parameter names and enums.
- Vector search may find relevant docs/examples, but final action construction must be checked against structured metadata and a real export.

## API and Control Room inspection workflow

Use `references/api/` for sanitized endpoint templates. The read-only helper `tools/aa_control_room.py` supports Global Value metadata, repository bot metadata, and bot dependency inspection. It is generated for the user to run locally; the agent must not execute it.

Commands:

```bash
python tools/aa_control_room.py global-values
python tools/aa_control_room.py bot <repository_file_id>
python tools/aa_control_room.py dependencies <repository_file_id>
python tools/aa_control_room.py dependencies <repository_file_id> --recursive
```

The helper reads `AA_BASE_URL` and `AA_AUTH_TOKEN` from `.env`. It performs GET requests only, redacts download URLs in output, and never runs or updates a bot.

### Global Values rules

- `/v1/globalvalues/basic/list` returns Global Value names and declared types (`STRING`, `BOOLEAN`, `NUMBER` in the supplied sample); it does not return the actual values.
- When designing a bot, check the available names/types and avoid hardcoding Global Value contents.
- Do not confuse Global Values with local bot variables or deployment credentials in `.env`.
- The exact Task Bot JSON representation for consuming a Global Value is not proven by this listing endpoint. Use a known-good exported node or an action schema before generating a serialized reference. Never invent the expression syntax.

### Repository inspection rules

- `/v2/repository/files/{file_id}` returns repository metadata such as bot name/path, type, version, status, permissions, tags, and URI.
- `/v2/repository/files/{file_id}/dependencies` returns dependency records. Recursively inspect each discovered Task Bot ID when a transitive graph is required; track visited IDs to avoid cycles.
- `dependencyType: NONE`, `dependencyType: SCANNED`, and `requiredByFileId` were observed in the supplied response. Treat other values as unknown until verified.
- Treat returned download URLs as ephemeral/sensitive. Do not persist or print them.

Use `tools/deploy_repository.py` for the user-run deployment workflow, `tools/pull_bots.py` to read a tree back, and `tools/download_actions.py` to harvest action shapes from a folder. `tools/build_hierarchy.py` predates the verified create endpoint and is superseded by `deploy_repository.py`; do not start from it.

Known request structures supplied by the user:
- Read Global Value metadata: `GET /v1/globalvalues/basic/list`.
- Read repository bot metadata: `GET /v2/repository/files/{file_id}`.
- Read bot dependencies: `GET /v2/repository/files/{file_id}/dependencies`.
- List packages in Control Room: `POST`-style JSON request to `/v3/packages/package/list` (the supplied cURL uses the default method with `--data-raw`, which implies POST). Body contains `filterRequest.fields`, `filter`, `sort`, and `page.offset/length`, plus `includeDownloadUrls`.
- Update bot content: `PUT /v2/repository/files/{repository_file_id}/content?hasErrors=false`, content type `application/vnd.aa.taskbot`, body is the complete Task Bot JSON. `hasErrors` is written, not reported: it sets the bot error flag, so `true` leaves a healthy bot marked with errors. Always send `false`, and read the stored `hasErrors` back from the file metadata to see whether the Control Room objected.
- Create a repository bot: `POST /v2/repository/files` with `contentType`, `name`, `description`, `parentFolderId`, `tags`. Verified by cURL; the response and its consequences are in `references/api/create-and-update-bot.md`. The file is created empty, so a create is always followed by a content `PUT`.
- Create a folder: `POST /v2/repository/folders/{parent_folder_id}` with body `{"folderName": "<name>"}`. Verified by cURL. Note the shape differs from the file create call (parent in the path, not in the body) — proof that endpoints here are not symmetric and must not be inferred from one another.
- List a folder's direct children: `POST /v2/repository/folders/{parent_folder_id}/list` with `fields`, `filter`, `sort`, `page`. Verified by cURL. It returns folders and bots together — split them by the `folder` boolean or `typeLabel` — and it paginates by `page.total`, so never treat a full page as the end. This listing, not a local state file, is the source of truth for what already exists: adopt what is there instead of creating a duplicate.
- Declare a bot's children: `PUT /v2/repository/files/{id}/dependencies` with body `{"childFileIds": [<file ids>]}`, response `"OK"`. Verified by HAR: the Bot Editor sends it after every content `PUT`, with an empty list when there is no `runTask`.
- Read a recorder screenshot: `GET /v2/repository/files/{id}/metadata/content?path=<uuid>.png`, returns `image/png`. Verified by HAR.
- Write a recorder screenshot: `POST /v2/repository/files` with `{"name": "<uuid>.png", "metadata": true, "parentFileId": "<bot id>", "contentType": "image/png", "isExpirable": false}`, then `PUT /v2/repository/files/{new id}/content` with the PNG bytes, once for the screenshot and once for the thumbnail. Then **assign** them: set `uiObject.capture = {thumbnailMetadataPath: <thumb name>, screenshotMetadataPath: <screenshot name>, screenshotRectangle: <element box>, thumbnailRectangle: {x:0,y:0,width,height of the thumbnail}, securelyRecorded: false}` and `PUT` the content. Taken from the Bot Agent's own client (it uploads during capture, so no browser HAR shows it) and **verified by deploy** on 2026-11-09: 14 objects showed their images in the Bot Editor. The deployer does it from `<module>/Screenshots/`. A PNG stays on the bot file across deploys as long as the content keeps the `capture` that points at it, so the local JSON must keep it.
- Renaming, moving, deleting, and the behaviour of creating a name that already exists remain unverified. Ask for the cURL.
- The package-list response supplied in the conversation reports `total=169` and a page length of 100. Treat this as a snapshot from that Control Room, not a global or permanent package count. The first page is incomplete; use pagination to retrieve all pages when the user runs the script or provides the complete response.

### Build/deploy output contract

For a modular request, generate:
- One `.json` per child bot and one for each parent, including the main bot.
- A dependency manifest (`automation-manifest.json`) with topological order and child input/output contracts.
- A Python script that validates the manifest, checks cycles and missing dependencies, loads `.env`, and updates existing bot file IDs in child-first order.
- `.env.example`, `.gitignore`, and a README with manual run instructions.
- A `README.md` in the repository root and in every module/process folder, each carrying the task summary table (bot, purpose, inputs with types, outputs with types) and a closing note on what is not yet serialized. Format in `references/architecture/modular-repository-conventions.md`.
- Do not include credentials in any JSON, manifest, Python source, logs, or ZIP.

### Tooling: always ship it with the bot

Whenever the user asks for a robot to be created, the deliverable is not only the JSON. Generate, in the same pass:

**File manifest.** Copy each template to the project under the name in the right column, not under the template's own name — a project whose deployer is called `deploy_repository.py` works, but stops matching its own README and every example in this skill:

| Template in the skill | Goes to the project as |
|---|---|
| `tools/deploy_repository.py` | `tools/deploy_bots.py` |
| `tools/validate_bot.py` | `tools/validate_bot.py` |
| `tools/download_actions.py` | `tools/download_actions.py` |
| `tools/pull_bots.py` | `tools/pull_bots.py` |
| `tools/apply_framework.py` | `tools/apply_framework.py` (only when the intake found a framework) |
| `tools/build_action_reference.py` | `tools/build_action_reference.py` |
| `tools/action_lookup.py` | `tools/action_lookup.py` |
| `references/schemas/aa-taskbot.schema.json` | `tools/aa-taskbot.schema.json` |

`tools/aa_control_room.py` and `tools/build_hierarchy.py` are not part of a generated project: the first is a read-only probe for ad-hoc inspection, the second is superseded by the deployer. The reader scripts import the deployer under either name, so a rename does not break them, but keep the table's names anyway.

1. **The action downloader**, from the template `tools/download_actions.py`: given a folder id it walks every subfolder, reads the bots in parallel (`AA_MAX_PARALLEL`, default 10) and writes the exact node of each distinct usage to `Actions/<Package>/<version>/<command>.<timestamp with milliseconds>.json`, flushing as it goes rather than at the end. The filename identifies nothing — the per-version `_index.json` carries the shape signature, the occurrence count and the bots it came from — so a re-run reuses the name of a usage already catalogued and the directory does not double each sweep. That directory is the project's own evidence tier: consult it before inferring any action's shape.
2. **The validator**, from the template `tools/validate_bot.py`, written to the project as `tools/validate_bot.py` together with a local copy of `references/schemas/aa-taskbot.schema.json` as `tools/aa-taskbot.schema.json`, so the project validates without reaching into the skill directory. It takes one file or a whole tree, carries `--self-test`, and exits 0 / 1 / 2.
3. **The deploy script**, from the template `tools/deploy_repository.py`: takes the main bot JSON and the **numeric id** of the Control Room target folder — the tenant is never an argument, it comes from `AA_BASE_URL` in `.env`, so the same command deploys to dev, qa or prod by swapping the `.env`. A URL passed to `--folder` is rejected, with the id extracted from it quoted in the error. It walks `TaskBot.runTask` references recursively, mirrors the local folder structure remotely, creates what is missing, rewrites each parent's `taskbotFile` to the child's `repository:///` URI, and uploads content leaves-first. Required behaviour, not optional: credentials only from `.env`, with an inline prompt on `HTTP 401` that takes a fresh token, retries the failed call and carries on — the Control Room token lasts about twenty minutes, less than a long sweep, and losing an hour of progress to an expiry is not acceptable; the value is never echoed, never written to disk, and a non-interactive run fails as before instead of blocking on input; dry-run as the default with `--apply` to write; idempotence driven by the folder listing, adopting an existing folder or bot found by name and falling back to a state file only as a cache; cycle and depth detection before the first HTTP call; and no bot execution ever.
4. **A `tools/README.md`** with a Mermaid flowchart of the deploy workflow, a table of the validator's checks, a parameter table (name, required, default, purpose), the numbered run instructions (`uv sync` and `.env` first, dry-run second, `--apply` third), what the state file holds, a table marking each endpoint verified or unverified, and the known limits.
5. **`.env.example` and `.gitignore`**, with `.env`, `.venv/` and the state file ignored.
6. **A `pyproject.toml`** declaring the dependencies, even when the deployer itself needs only the standard library (`jsonschema` for validation belongs there).
7. **The project artifacts**: `CLAUDE.md` and `.claude/rules/{architecture,coding-standards,testing,security}.md`, filled from the intake answers. See `references/architecture/project-intake.md`.
8. **The framework applier**, `tools/apply_framework.py`, whenever the intake turned up a framework: it wraps every bot in it, filling the template's placeholders (author, description, the markers that say where the bot's own steps go) instead of copying them, and unwrapping a bot's own try/catch when the envelope already provides one. Idempotent, so it can run after every edit.

**A create is not a deploy, and a 200 is not proof.** The deployer must read the file metadata after every content `PUT` and require `size > 0`, aborting the whole run on the first failure. Creating a bot always returns `size: "0"`; without that check a run leaves a tree of empty bots that look deployed. See the findings in `references/api/create-and-update-bot.md`.

**Package versions are resolved from the Control Room, never written as a placeholder.** A new bot takes the current version from `POST /v3/packages/package/list`; a bot that already carries a real version keeps it, because that is the version the published robot runs on; the latest or a specific version is used only when the user asks. Write the resolved version back into the local JSON. Never invent a version, and stop if the package name is not in that Control Room's catalogue.

**The deploy is gated by the validator.** Before its first HTTP call the deploy script imports the validator, runs it over every bot in the dependency graph and over the manifest, and aborts with a non-zero exit when anything fails — nothing is created and nothing is uploaded, `--apply` included. Do not add a flag to skip it.

### Python environment: uv first

Use [uv](https://docs.astral.sh/uv/) for every environment and dependency operation in this skill's projects: `uv sync` to create `.venv` and install from `pyproject.toml`, `uv add <package>` to add one, `uv run python <script>` to run. Version the `pyproject.toml` and `uv.lock`; ignore `.venv/`. Write the commands in the READMEs and in the reply in that form.

Check with `uv --version` before relying on it. **If uv is not installed, ask the user whether to install with uv or with pip** — do not pick for them, and do not silently fall back to `pip install` into the system interpreter.

Explain how to run it in the reply as well: exact command line, which parameters matter, and that the first run should be a dry-run.

Diagrams go in the repository's Markdown as Mermaid, not as a separate artifact, unless the user asks for one.

## Output contract

When returning a bot:
- Return the complete JSON when requested, not an unexplained fragment.
- Include a validation report.
- Include the package/version manifest.
- Include assumptions and unknowns.
- Include a diff for edits.
- Do not call the JSON "AA-valid" unless it has passed import validation in the target environment.
