# Automation Anywhere A360 Skill Pack

A reusable agent skill for understanding Automation 360 packages/actions and working with Task Bot JSON.

## Contents

- `SKILL.md` — agent instructions and workflows.
- `references/commands/` — command/package knowledge distilled from official docs.
- `references/schemas/` — starter JSON Schemas for the supplied export shape and typed values.
- `references/architecture/` — serialization model, package governance, validation rules, AI architecture.
- `examples/` — sample JSON and canonical intermediate model.
- `tools/` — validation, read-only Control Room inspection, action harvesting, framework application and deployment helpers. All are templates: they are copied into the generated project, not run from here.
- `references/sources.md` — official documentation URLs and evidence notes.

## Important limitations

This is a research-backed starter knowledge base, not a complete dump of all Automation Anywhere package internals. Public docs describe package behavior and UI configuration but do not provide a complete formal JSON serialization schema for every action. The supplied user export is used as a structural sample. Confirm action-specific JSON payloads with exports from the target Control Room before production generation.

## Suggested use

1. Put this folder in the agent's skill directory.
2. Ensure the runtime loads `SKILL.md`.
3. Keep `references/` available to retrieval.
4. Add sanitized, known-good bot exports from your environment under `examples/exports/`.
5. Update the package catalog from your Control Room and official package release notes.
6. Run `uv run python tools/validate_bot.py examples/sample-user-shape.json`.

## Generated validation helpers

Requires Python 3.10+ and `jsonschema` only if schema validation is enabled. The base parser runs with the Python standard library.

Install with uv, never into the system interpreter:

```bash
uv sync          # from the project's pyproject.toml
uv add jsonschema
uv run python tools/validate_bot.py <file|dir>
```

If `uv --version` fails, ask the user whether to use uv or pip before installing anything.

- `tools/validate_bot.py <file|dir>` — one export or a whole modular tree: root sections, duplicate variables, `uid` uniqueness across the repository, `$variable$` resolution, and `automation-manifest.json` build order and cycles.
- `tools/validate_bot.py --self-test` — proves the checks fire on deliberately broken documents. Run it before trusting a clean sweep, above all over bots whose `nodes` are still empty.
- `tools/setup_project.py [--dir X] [--project N] [--author A] [--force] [--dry-run]` — scaffolds a whole project: folders, every tool under its project name, `CLAUDE.md`, `.claude/rules/`, `.env.example`, `.gitignore`, `pyproject.toml`, and the intake questions. Idempotent. Run this first when asked to structure a project.
- `tools/build_action_reference.py` — distils `Actions/` into `references/commands/generated/`: 85 packages, 777 versions, 2931 package/version/command combinations, with per-version differences. Derived data; edit the generator, not the output.
- `tools/action_lookup.py <Package> <command> [--version X] [--diffs] [--find text] [--list]` — queries that catalog one action at a time. The catalog is 5.9 MB; never read it whole.
- `tools/download_actions.py <folder_id>` — walks a folder and writes each action's exact node to `Actions/<package>/<version>/<command>.json`. The strongest evidence a project can hold: that environment, that version, that usage. GET only.
- `tools/apply_framework.py <dir>` — wraps the project's bots in its subtask framework (Header, Process, try/catch with logging), filling the template's placeholders rather than copying them through.
- `tools/pull_bots.py <file_id>` — caminho inverso do deploy: baixa o JSON de um bot e, recursivamente, de toda a árvore de filhas, espelhando as pastas do repositório. Só faz GET.
- `tools/deploy_repository.py --main <MAIN.json> --folder <folder_id>` — template for the deployer shipped with every generated robot: creates and updates the whole tree in the Control Room, mirroring the local folders. Dry-run by default; `--apply` writes. Runs the validator first and refuses to deploy when it fails. Reads `.env`, never runs a bot.

Both templates are copied into the generated project as `tools/validate_bot.py` and `tools/deploy_bots.py`, next to a local copy of `references/schemas/aa-taskbot.schema.json`. That schema is permissive and derived from one export: passing is not evidence that a bot imports or runs.

## Modular architecture and safe API handling

The default design is reusable child bots called by parent bots, with the main bot built last. Each child has its own explicit input/output contract and its own AA variable types. Build order is dependency-aware: leaf children first, then intermediate parents, then the main orchestrator.

The agent must not execute cURLs, HTTP requests, Task Bots, or generated deployment scripts. It may generate sanitized JSON and Python for the user to run manually. The supplied Python helper updates only existing repository file IDs; it does not execute bots.

### Credentials

Only request structure is retained from user cURLs. The `x-authorization` value and any cookies/tokens are intentionally omitted. Set `AA_AUTH_TOKEN` in a local `.env`; never commit or include `.env` in the ZIP. If a live token was pasted into chat, revoke/rotate it.

### Read-only Control Room inspection

`tools/aa_control_room.py` uses `AA_BASE_URL` and `AA_AUTH_TOKEN` from `.env`:

```bash
python tools/aa_control_room.py global-values
python tools/aa_control_room.py bot <repository_file_id>
python tools/aa_control_room.py dependencies <repository_file_id>
python tools/aa_control_room.py dependencies <repository_file_id> --recursive
```

It supports:

- Listing Global Value names and types (not their actual values).
- Inspecting repository bot metadata by file ID.
- Listing direct dependencies or recursively traversing discovered Task Bots.

See `references/api/global-values-and-repository-inspection.md` for observed response shapes and safe generation rules. The helper performs GET requests only; it does not download, update, or execute bots. The agent must not run it on the user's behalf.

**Important Global Value serialization caveat:** knowing a Global Value name/type does not establish how to serialize its reference inside Task Bot JSON. Use a known-good exported action/node before generating that reference.

### Current endpoint evidence

- Global Value metadata: `GET /v1/globalvalues/basic/list`.
- Repository bot metadata: `GET /v2/repository/files/{file_id}`.
- Bot dependencies: `GET /v2/repository/files/{file_id}/dependencies`.
- Package list: `/v3/packages/package/list`, JSON body with `filterRequest` and pagination.
- Existing Task Bot content update: `PUT /v2/repository/files/{repository_file_id}/content?hasErrors=true`, content type `application/vnd.aa.taskbot`.
- The provided update request does not establish how to create a new repository file. A separate create-file cURL is required before the skill can safely generate a true create-from-scratch deployment flow.
