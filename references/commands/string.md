# String package

**Official documentation:** https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-string-operation-command

Purpose: compare strings, get length, change case, find/replace, split, extract, reverse, trim, convert, and assign/concatenate strings.

## Documented action inventory

Assign, Extract text, Compare, Evaluate variable, Find, Length, Lowercase, Generate random string, Replace, Reverse, Split, Substring, To boolean, To locale number, To number, Trim, Uppercase.

## Assign

**Docs:** https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-string-operation-command/string-package-assign-action

- Internal command observed in supplied export: `assign`.
- Package internal name observed in supplied export: `String`.
- Purpose: assign or concatenate strings.
- UI source field is optional.
- UI destination is a String variable.
- Supports variables and values; docs show concatenation using `$var1$$var2$`.
- To emit a literal dollar sign, enter `$$` in the documented UI field.

**Observed JSON shape from user-provided export only:**

```json
{
  "commandName": "assign",
  "packageName": "String",
  "disabled": false,
  "attributes": [
    {
      "name": "sourceString",
      "value": {
        "type": "STRING",
        "string": "literal"
      }
    }
  ],
  "returnTo": {
    "type": "VARIABLE",
    "variableName": "destinationVariable"
  }
}
```

This is a sample-derived shape, not a complete version-independent contract. Confirm against a known-good export for the target String package version.

## Other actions

The package action inventory is official, but this skill does not yet contain complete per-action serialized schemas. Do not generate them by guessing. Add a sanitized export for each action/version and document its parameter contract.
