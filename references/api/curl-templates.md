# Sanitized cURL templates

## List packages

```bash
curl --request POST \
  --url "${AA_BASE_URL}/v3/packages/package/list" \
  --header "accept: application/json" \
  --header "content-type: application/json" \
  --header "x-authorization: ${AA_AUTH_TOKEN}" \
  --data-binary @references/api/package-list.request.json
```

## Update existing Task Bot content

```bash
curl --request PUT \
  --url "${AA_BASE_URL}/v2/repository/files/${AA_REPOSITORY_FILE_ID}/content?hasErrors=true" \
  --header "accept: */*" \
  --header "content-type: application/vnd.aa.taskbot" \
  --header "x-authorization: ${AA_AUTH_TOKEN}" \
  --data-binary @bots/child-example.json
```

These templates are documentation only. The agent must not execute them. The user runs them manually if desired.
