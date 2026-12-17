# Authentication

Sanitized from a cURL and response supplied by the user. No credential value is recorded here; everything comes from `.env` at runtime.

## Get a token — VERIFIED

```
POST {AA_BASE_URL}/v2/authentication
accept: application/json
content-type: application/json

{"username": "<user>", "apiKey": "<key>", "multipleLogin": false}
```

No `x-authorization` header: this is the call that produces one. `password` replaces `apiKey` when there is no key; do not send both.

Response, trimmed to what a client uses:

```json
{
  "token": "eyJhbGciOiJSUzUxMiJ9…",
  "ttlSeconds": "1199",
  "tenantUuid": "…",
  "user": {"id": "…", "username": "…", "multipleLoginAllowed": false,
           "apiKeyCreatedOn": "…", "apiKeyExpirationTime": "…",
           "licenseFeatures": ["DEVELOPMENT"], "roles": [{"id": "…", "name": "…"}]},
  "permissions": [{"action": "view", "resourceType": "repositorymanager"}, …]
}
```

Notes that matter for a client:

- **`ttlSeconds` is the whole point.** `"1199"` — just under twenty minutes — is why every long operation against this Control Room died halfway before. Store the issue time, refresh before the deadline rather than waiting for the 401, and keep a margin: client and server clocks differ.
- It is a **string**, not a number.
- `apiKey` beats `password`: it is revocable, has its own validity (`apiKeyExpirationTime`, one year in the observed response) and can be rotated without touching the account. Generate it in the Control Room under the user's own profile; it requires the `generateapikey` permission on `api`.
- `multipleLogin: false` invalidates the user's other session, which in practice logs the browser out. Set it to `true` when the person will keep using the Control Room UI while a script runs.
- `permissions` is a flat list of `{action, resourceType}`. Useful to explain a later 403 — for example, a sweep needs `view` on `repositorymanager`, and a deploy needs more than that. Do not cache it as authorization logic; let the server decide and read the error.
- Nothing from the response other than the token belongs in a log. The token itself never does.

## Client behaviour this enables

| Mode | Behaviour |
|---|---|
| `api` | Authenticate on the first call, refresh when `ttlSeconds` is nearly up, and re-authenticate once on an unexpected 401. No human in the loop, which is what makes CI and long sweeps possible |
| `manual` | A token pasted into `.env`. On 401, stop and ask for a new one at the terminal, retry that call and continue |

Both keep the token in memory only. Writing a fetched token back into `.env` would spread a short-lived secret across disk for no gain.

Environment variables: `AA_LOGIN_MODE` (`api` | `manual`), `AA_USERNAME`, `AA_API_KEY`, `AA_PASSWORD`, `AA_MULTIPLE_LOGIN`, `AA_AUTH_TOKEN`.
