# File and Folder Attributes package

- **Control Room version:** `2.1.0-20211018-153636`
- **Status in supplied snapshot:** `DEFAULT`
- **Command count:** 5
- **Iterators:** 0 | **Conditionals:** 0 | **Exceptions:** 0 | **Variables:** 0
- **Action-level coverage:** `not-retrieved`

## Action inventory

The supplied package-list API response reports **5 commands**, but does not include their names, action schemas, parameter definitions, or serialized node payloads. Those details have not been inferred.

## JSON construction example

### Safe structural template (NOT a deployable action)

The following shows only the outer node pattern observed in supplied Task Bot exports. Replace every placeholder only after retrieving the exact action node from a known-good export or the matching package/action schema. It is deliberately not populated with guessed command names or attributes.

```json
{
  "uid": "<new-unique-uid>",
  "packageName": "FileFolderAttributes",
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
