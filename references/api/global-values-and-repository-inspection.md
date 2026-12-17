# Control Room: Global Values, Bot Metadata, and Dependencies

These endpoints were observed in user-supplied cURL requests from an Automation 360 Control Room. They are environment-specific API observations, not a guarantee that every Control Room release exposes identical contracts.

## Authentication and base URL

- Base URL: `AA_BASE_URL` from `.env`, for example `https://<control-room-host>`.
- Authentication: `x-authorization: <AA_AUTH_TOKEN>` from `.env`.
- Never persist a real token in this file, examples, generated bot JSON, logs, or source control.
- Use only the minimum headers needed: `accept: application/json` and `x-authorization`.

## 1. List Global Values

**Observed request**

```http
GET /v1/globalvalues/basic/list
Accept: application/json
x-authorization: ${AA_AUTH_TOKEN}
```

**Observed response shape**

```json
{
  "list": [
    { "name": "AADefaultDateFormat", "type": "STRING" },
    { "name": "AAE_EmailSettings_ssl", "type": "BOOLEAN" },
    { "name": "OktaURL", "type": "STRING" },
    { "name": "AAE_EmailSettings_host", "type": "STRING" },
    { "name": "AAApplicationPath", "type": "STRING" },
    { "name": "AAE_EmailSettings_auth", "type": "BOOLEAN" },
    { "name": "AAEnvironment", "type": "STRING" },
    { "name": "AAE_EmailSettings_port", "type": "NUMBER" }
  ]
}
```

The observed endpoint returns the **names and declared types** of Global Values. It does not return their actual values. Do not claim that this endpoint reads secret or runtime values.

### How the agent should use this information when generating bots

1. Fetch/list Global Value metadata through the user-run helper or use a response supplied by the user.
2. Resolve the exact Global Value name and type before designing a reference.
3. Keep Global Values distinct from bot variables and `.env` deployment credentials.
4. Do not hardcode a Global Value's current value into the bot JSON.
5. The exact Task Bot node serialization for reading/using a Global Value is **not established by this list endpoint**. To emit a Global Value reference in a bot action, first inspect a known-good exported bot that uses one, or obtain the relevant package/action schema. Until then, report the metadata and mark the serialization as unknown rather than inventing an expression or JSON node.

## 2. Get Repository File / Bot Metadata

**Observed request**

```http
GET /v2/repository/files/{file_id}
Accept: application/json
x-authorization: ${AA_AUTH_TOKEN}
```

**Observed response shape (representative; identifiers are examples)**

```json
{
  "id": "<file_id>",
  "parentId": "<parent_folder_id>",
  "name": "<bot_name>",
  "path": "Automation Anywhere\\Bots\\<folder>\\<bot_name>",
  "description": "",
  "type": "application/vnd.aa.taskbot",
  "size": "3426",
  "folder": false,
  "locked": false,
  "lockedBy": "0",
  "createdBy": "<user_id>",
  "lastModifiedBy": "<user_id>",
  "lastModified": "<ISO-8601 timestamp>",
  "permission": {
    "delete": false,
    "download": false,
    "upload": true,
    "run": true,
    "viewContent": true,
    "editContent": true
  },
  "workspaceId": "<workspace_id>",
  "botStatus": "NEW",
  "hasErrors": true,
  "workspaceType": "PRIVATE",
  "uri": "repository:///Automation%20Anywhere/Bots/<path>?fileId=<file_id>&workspace=PRIVATE&version=0&label=",
  "version": "<repository_version>",
  "versionNumber": "0",
  "hasTriggers": false,
  "isEdited": false,
  "uuid": "<bot_uuid>",
  "tags": [
    { "namespace": "INTENDED_TARGET", "value": "WINDOWS" },
    { "namespace": "COMPATIBLE_TARGET", "value": "WINDOWS" }
  ],
  "typeLabel": "TASK_BOT"
}
```

The response may include additional fields. Preserve and inspect unknown metadata; do not assume all fields are always present. Permission flags are authoritative for the current response/user only and may change.

## 3. Get Bot Dependencies

**Observed request**

```http
GET /v2/repository/files/{file_id}/dependencies
Accept: application/json
x-authorization: ${AA_AUTH_TOKEN}
```

**Observed response shape**

```json
{
  "dependencies": [
    {
      "id": "<root_or_dependency_file_id>",
      "name": "<bot_name>",
      "path": "Automation Anywhere\\Bots\\<folder>\\<bot_name>",
      "size": "3426",
      "type": "application/vnd.aa.taskbot",
      "dependencyType": "NONE",
      "url": "<download_url>",
      "requiredByFileId": "0",
      "version": "<repository_version>",
      "lockedBy": "0",
      "botStatus": "NEW",
      "permission": { "viewContent": false, "editContent": false },
      "versionNumber": "0",
      "label": "",
      "etag": "<etag>",
      "tags": [
        { "namespace": "INTENDED_TARGET", "value": "WINDOWS" }
      ]
    },
    {
      "id": "<child_bot_file_id>",
      "name": "<child_bot_name>",
      "path": "Automation Anywhere\\Bots\\<folder>\\<child_bot_name>",
      "type": "application/vnd.aa.taskbot",
      "dependencyType": "SCANNED",
      "requiredByFileId": "<parent_bot_file_id>"
    }
  ]
}
```

Interpretation grounded in the observed response:

- `dependencyType: NONE` appeared on the requested root bot.
- `dependencyType: SCANNED` appeared on a discovered child dependency.
- `requiredByFileId` links a dependency to the bot that requires it; `0` appeared on the root.
- Treat other dependency types as opaque until observed/documented.
- The response can include a download URL. Treat it as sensitive/ephemeral; do not persist or print it. If a download workflow is later added, use a freshly returned URL and verify its authentication requirements.

## 4. Recursive dependency discovery

For a complete dependency graph, request `/dependencies` for each discovered Task Bot file ID, recursively, while tracking visited IDs to avoid cycles and duplicate requests. Record at least:

- `id`, `name`, `path`, `type`, `dependencyType`, `requiredByFileId`;
- `version`, `versionNumber`, `etag` when present;
- `tags` and permission flags when present.

Do not infer that the first dependency response is necessarily the full transitive closure. Recursively inspect each child unless the endpoint's behavior has been verified for the target Control Room.

## 5. Operational safety

- These are read-only GET operations. They do not create, update, or run bots.
- The assistant/agent may generate code to call them, but must not execute HTTP requests or scripts under the user's established execution boundary.
- Never print `x-authorization`, cookies, or signed download URLs.
- Use timeouts, check HTTP status, validate response JSON, and redact sensitive fields from diagnostic output.
