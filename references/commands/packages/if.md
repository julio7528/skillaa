# If package

- **Control Room version:** `3.8.0-20241115-115929`
- **Status in supplied snapshot:** `DEFAULT`
- **Command count:** 3
- **Iterators:** 0 | **Conditionals:** 0 | **Exceptions:** 0 | **Variables:** 0
- **Action-level coverage:** `partial`

- **Official documentation entry:** https://docs.automationanywhere.com/r/automation-360/cloud-if-command

## Action inventory

The following actions are present in the current local knowledge base. Serialization status is shown per action.

- **If** — `commandName`: `if`; serialization: `sample-observed`
- **Else if** — `commandName`: `not verified`; serialization: `documented-behavior-only`
- **Else** — `commandName`: `not verified`; serialization: `documented-behavior-only`

## JSON construction example

### Safe structural template (NOT a deployable action)

The following shows only the outer node pattern observed in supplied Task Bot exports. Replace every placeholder only after retrieving the exact action node from a known-good export or the matching package/action schema. It is deliberately not populated with guessed command names or attributes.

```json
{
  "uid": "<new-unique-uid>",
  "packageName": "If",
  "commandName": "<exact-command-name-from-export>",
  "attributes": [
    // Copy exact typed attribute objects from a known-good node.
  ]
}
```

### Required evidence to complete this package

1. Official package documentation, including every action subpage (recursively).
2. Exact action input/output fields, required/optional status, enums, and variable types.
3. At least one real serialized node per action, preferably exported from the target Control Room and package version.
4. Nested child structures for conditions, iterators, and exception handlers where applicable.

Do not use the structural template as a bot node until its placeholders have been replaced with verified data.
