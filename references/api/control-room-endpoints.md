# Control Room API request structures (user-provided cURL snapshots)

These are sanitized structural observations, not a vendor-published API contract. Confirm endpoint behavior against the target Control Room before use.

## 1. List available packages

- Method: `POST` (inferred from cURL body submission; the supplied cURL did not explicitly specify `--request`).
- Path: `/v3/packages/package/list`
- Content-Type: `application/json`
- Authentication: `x-authorization: ${AA_AUTH_TOKEN}` (token value is never stored here).
- Example body:

```json
{
  "filterRequest": {
    "fields": [],
    "filter": null,
    "sort": [{"field": "label", "direction": "asc"}],
    "page": {"offset": 0, "length": 100}
  },
  "includeDownloadUrls": false
}
```

The captured response snapshot indicates `page.total = 169` and `page.totalFilter = 169`; the request asked for 100 records. Therefore, the supplied response is paginated and does not prove that all packages are present in the first page. Iterate `offset` by `length` until all pages have been collected. Treat package versions and counts as environment-specific snapshots.

## 2. Update an existing Task Bot content file

- Method: `PUT`
- Path: `/v2/repository/files/{repository_file_id}/content`
- Query: `hasErrors=true`
- Content-Type: `application/vnd.aa.taskbot`
- Authentication: `x-authorization: ${AA_AUTH_TOKEN}`
- Body: the complete Task Bot JSON document.

The supplied example uses repository file ID `102825716` and the same bot JSON shape included in the user-provided sample. That ID is example data, not a default. The request updates an existing repository file; it does not demonstrate creating a new file.

## Authentication and environment

Required `.env` variables:

```dotenv
AA_BASE_URL=https://your-control-room-host
AA_AUTH_TOKEN=
```

Never commit `.env`. Commit only `.env.example` with empty values. Do not store tokens in cURL fixtures, docs, tests, manifests, or logs.

## Header policy

Keep only headers required for the API request:
- `accept`
- `content-type`
- `x-authorization`

Do not copy browser-generated `sec-ch-*`, `sec-fetch-*`, `user-agent`, `origin`, `referer`, `priority`, `pragma`, or cache headers by default. Add a header only when a verified response proves it is required.
