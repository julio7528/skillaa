# Create and update a repository bot

Sanitized from cURL supplied by the user. No token, cookie or session identifier is recorded here; the deployer reads `AA_AUTH_TOKEN` from `.env` at runtime.

## Create a Task Bot file — VERIFIED

```
POST {AA_BASE_URL}/v2/repository/files
accept: application/json
content-type: application/json
x-authorization: {AA_AUTH_TOKEN}

{
  "contentType": "application/vnd.aa.taskbot",
  "name": "<bot name, no extension>",
  "description": "",
  "parentFolderId": "<numeric folder id>",
  "tags": [{"namespace": "INTENDED_TARGET", "value": "WINDOWS"}]
}
```

Browser fingerprint headers in the original cURL (`sec-ch-*`, `user-agent`, `origin`, `referer`, `priority`, `pragma`) are not required and are not copied.

Observed response, trimmed to the fields a deployer uses:

```json
{
  "id": "102837114",
  "parentId": "102837113",
  "name": "teste",
  "path": "Automation Anywhere\\Bots\\Sandbox\\<user>\\Demo\\teste",
  "type": "application/vnd.aa.taskbot",
  "folder": false,
  "botStatus": "NEW",
  "workspaceType": "PRIVATE",
  "version": "0",
  "uuid": "47d777b8-...",
  "tags": [{"namespace": "INTENDED_TARGET", "value": "WINDOWS"}]
}
```

Notes taken from the response:

- The file is created **empty** (`size: "0"`, `version: "0"`, `botStatus: "NEW"`). A create must always be followed by a content `PUT`.
- `id` is the `repository_file_id` used by every later call.
- `path` is the repository path as the Control Room spells it, backslash separated and rooted at `Automation Anywhere\Bots\...`. It is **not** the value `taskbotFile` takes — see below.
- The folder id in the Control Room URL `#/bots/repository/private/folders/<id>` is the same `parentFolderId` the API takes.

## Update bot content — VERIFIED

```
PUT {AA_BASE_URL}/v2/repository/files/{repository_file_id}/content?hasErrors=false
content-type: application/vnd.aa.taskbot
x-authorization: {AA_AUTH_TOKEN}

<complete Task Bot JSON document>
```

The body is the whole bot document, not a patch.

**`hasErrors` is written, not reported.** The query parameter sets the bot's error flag in the repository; it does not describe the request. Sending `hasErrors=true` leaves the bot marked as having errors after the upload even when the content is valid, and the flag sticks until another write clears it — it then shows in the UI and comes back in the file metadata. The Bot Editor sends `false` when saving a healthy bot, and a deployer should always send `false`. Read the stored `hasErrors` back from `GET /v2/repository/files/{id}` to find out whether the Control Room itself objected to the content.

## `taskbotFile` takes a `repository:///` URI — VERIFIED

A parent binds a child through a URI, not through the path the API prints:

```json
{"name": "taskbot", "value": {"type": "TASKBOT",
  "taskbotFile": {"type": "FILE",
    "string": "repository:///Automation%20Anywhere/Bots/ViacomCBS/Library/General/Get%20TaskBot%20Name"},
  "taskbotInput": {"type": "DICTIONARY", "dictionary": [...]}}}
```

Three differences from the `path` field returned by `/v2/repository/files/{id}`:

| | `path` from the API | `taskbotFile.string` |
|---|---|---|
| Prefix | none | `repository:///` |
| Separator | backslash | forward slash |
| Spaces | literal | `%20`, each segment URL-encoded |

Writing the backslash path there is accepted by the content `PUT` and the bot saves, but the child is **not bound**: `GET /v2/repository/files/{id}/dependencies` on the parent comes back without those children. After correcting the format on a nine-bot tree, the same call returned all eight children. So an empty dependency list on a parent that clearly calls children is the symptom of this exact mistake, and the dependencies endpoint is the cheapest way to check that a deployment bound correctly.

The URI is also what `taskbotFile` holds when reading a bot back, so a deployer must parse it (strip the prefix, URL-decode) as well as produce it.

## Read bot content — VERIFIED

```
GET {AA_BASE_URL}/v2/repository/files/{repository_file_id}/content
accept: application/vnd.aa.taskbot
x-authorization: {AA_AUTH_TOKEN}
```

Returns the stored Task Bot JSON. Two uses, both important:

1. **Verification after a deploy.** `size > 0` proves something was written; only reading the content back shows what the Control Room actually kept — a variable it dropped, a node it refused, a package version it rewrote. A deployer should compare the stored document against what it sent and stop on a mismatch.
2. **Learning the real action serialization.** This is the way out of the "no verified `commandName`" dead end that blocks every non-orchestration package. Two ways in, both producing `verified-export` evidence, the strongest tier in this skill. Narrow: have the user build a small reference bot in the Bot Editor with the actions needed, then read it back. Wide, and usually better value: point `tools/download_actions.py` at a folder id and let it walk every bot under it, writing each action's exact node to `Actions/<package>/<version>/<command>.json`. On a twelve-bot folder that produced 48 files across 15 packages. Read that directory before inferring any action's shape.

## Create a folder — VERIFIED

```
POST {AA_BASE_URL}/v2/repository/folders/{parent_folder_id}
accept: application/json
content-type: application/json
x-authorization: {AA_AUTH_TOKEN}

{"folderName": "<folder name>"}
```

The parent id goes in the **path**, not in the body, and the body carries a single `folderName` key. This is a different shape from the file create call, which posts to `/v2/repository/files` with `parentFolderId` in the body — do not merge the two.

Observed response, trimmed:

```json
{
  "id": "102835962",
  "parentId": "102837113",
  "name": "teste2",
  "path": "Automation Anywhere\\Bots\\Sandbox\\<user>\\Demo\\teste2",
  "type": "application/vnd.aa.directory",
  "folder": true,
  "folderCount": "0",
  "botStatus": "DRAFT",
  "typeLabel": "FOLDER",
  "uuid": "",
  "permission": { "delete": false, "createFolder": false, "...": false }
}
```

Notes:

- `type` is `application/vnd.aa.directory` and `folder` is `true`; use either to tell a folder from a bot in any listing.
- A new folder reports `botStatus: "DRAFT"`, while a new bot file reports `"NEW"`. Do not treat `botStatus` as a bot-only field.
- `uuid` comes back empty for a folder and populated for a file.
- The `permission` block is all `false` in the observed response for the folder's own creator. Treat it as informational, not as an authorization check to replicate.
- Creating a folder that already exists is not covered by this sample. Until that is observed, the deployer catches the failure and tells the user to register the existing id in the state file.

## List a folder's children — VERIFIED

```
POST {AA_BASE_URL}/v2/repository/folders/{parent_folder_id}/list
accept: application/json
content-type: application/json
x-authorization: {AA_AUTH_TOKEN}

{
  "fields": [],
  "filter": null,
  "sort": [
    {"field": "directory", "direction": "desc"},
    {"field": "typeLabel", "direction": "desc"},
    {"field": "name", "direction": "asc"}
  ],
  "page": {"offset": 0, "length": 100}
}
```

Observed response:

```json
{
  "page": {"offset": 0, "total": 2, "totalFilter": 2},
  "list": [
    {"id": "102835962", "name": "teste2", "folder": true,  "type": "application/vnd.aa.directory", "typeLabel": "FOLDER",   "botStatus": "DRAFT", "size": "0",   "uuid": ""},
    {"id": "102837114", "name": "teste",  "folder": false, "type": "application/vnd.aa.taskbot",   "typeLabel": "TASK_BOT", "botStatus": "NEW",   "size": "477", "uuid": "47d777b8-..."}
  ]
}
```

Notes:

- Returns the folder's **direct children**, folders and bots together. Separate them with `folder` (boolean) or `typeLabel` (`FOLDER` / `TASK_BOT`), not by guessing from the name.
- `page.total` drives pagination. Page until `offset + len(list) >= total`; a 100-row page is not proof there is nothing more, the same rule as the package list endpoint.
- `totalFilter` is the count after `filter`; with `filter: null` it equals `total`.
- `permission` here reflects what the caller may do on each item and is richer than the all-`false` block returned by folder creation. Do not cache the create-time permissions as if they were current.
- `size` and `version` move once content has been uploaded (`"477"` and `"2"` for a bot that received one `PUT`), which makes this listing a cheap way to confirm a deploy landed.

This makes the listing, not the local state file, the source of truth for what already exists. A deployer should adopt an existing folder or bot found by name instead of creating a duplicate, and treat its state file as a cache.

Still unverified in this area: renaming, moving, deleting, and the behaviour of creating a folder or bot whose name already exists. Do not infer them from the calls above — the create-folder and create-file shapes already differ from each other.

## Findings from a real deployment run

Both of these came from an actual `--apply` against a Control Room and cost a full tree of broken bots. Treat them as requirements, not advice.

### A created bot is an empty bot — confirm the content landed

Create and content-upload are two different calls, and the create always returns `size: "0"`. A deployer that treats a successful `POST` as "bot deployed" produces a repository full of empty bots that look created in the UI. After every content `PUT`, read `GET /v2/repository/files/{id}` and require `size` greater than `0`; stop the whole run on the first failure rather than carrying on through the remaining bots.

Also check the `PUT` response body: a 200 can still carry `errorCode` / `errorMessage` / `message`. An HTTP status alone does not prove the content was stored.

### Package versions come from the Control Room, never from a placeholder

A document whose `packages[].version` still holds a placeholder such as `REPLACE_WITH_CONTROL_ROOM_VERSION` is accepted by the API and lands in the repository, where the bot then opens broken in the Bot Editor. Resolve versions before the `PUT`, from `POST /v3/packages/package/list` (paginated; the catalogue in this skill is a 100-row first page of 169 and does not even contain `TaskBot`). Match on the item's `name` and take `packageVersion`, preferring `status: "DEFAULT"`.

Version policy, as the user specified it:

| Case | Version to use |
|---|---|
| Creating a bot, or any placeholder / empty version | The current version from the Control Room catalogue — a new bot starts on the latest |
| Updating a bot that already carries a real version | Keep it. The published robot runs on that version; upgrading a package is a decision, never a side effect of a deploy |
| User asks for the latest | Fetch the catalogue and update |
| User asks for a specific version | Pin that one |

Never invent a version. If the package name is not in that Control Room's catalogue, stop and say so. After resolving, write the version back into the local JSON so the repository stops carrying placeholders and the next run knows which version the robot is on.

## Order of operations for a modular deployment

1. Resolve the dependency graph, leaves first.
2. Ensure the folder chain exists under the target folder id (`POST /v2/repository/folders/{parent_id}` per missing level, parent id from the previous response).
3. `POST` to create each bot that has no id yet; reuse the id otherwise.
4. Rewrite each parent's `taskbotFile` references to the children's repository paths.
5. Resolve `packages[].version` by the policy above, writing the result back to the local JSON.
6. `PUT` the content of each bot in the same leaves-first order.
7. After each `PUT`, read the file metadata and require `size > 0`. Abort the run if it is still zero.
8. Stop. Deployment never triggers a run.
