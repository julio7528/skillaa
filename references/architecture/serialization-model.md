# Automation 360 Task Bot serialization model

## Root-level shape observed in the supplied export

```json
{
  "triggers": [],
  "nodes": [],
  "variables": [],
  "packages": [],
  "properties": {},
  "workItemTemplateName": null
}
```

This is an observed shape from a user-provided export, not a vendor-published universal contract.

## Observed node shape

Common fields in the supplied sample:

- `uid`: GUID-like identifier.
- `commandName`: internal command identifier, e.g. `assign`, `runTask`, `if`, `capture`.
- `packageName`: package identifier, e.g. `String`, `TaskBot`, `If`, `Recorder`.
- `disabled`: boolean.
- `attributes`: array of named typed values.
- `returnTo`: optional output binding.
- `children`: nested nodes for compound structures.
- `branches`: additional branch structures (observed as an empty array in the sample).

Do not assume every node has every field. Preserve fields not understood.

## Attribute envelope

Observed pattern:

```json
{
  "name": "sourceString",
  "value": {
    "type": "STRING",
    "string": "literal"
  }
}
```

Some compound attributes have their own nested `attributes` array:

```json
{
  "name": "condition",
  "value": {
    "type": "CONDITIONAL",
    "conditionalName": "stringVariable",
    "packageName": "String"
  },
  "attributes": [
    {
      "name": "variable",
      "value": {
        "type": "STRING",
        "expression": "$variableName$"
      }
    }
  ]
}
```

The supplied sample has `attributes` nested beside the parent `value`; do not normalize this into another structure without export evidence.

## Typed values observed

The sample contains `STRING`, `NUMBER`, `BOOLEAN`, `VARIABLE`, `TASKBOT`, `FILE`, `UIOBJECT`, `WINDOW`, and `CONDITIONAL`.

A `NUMBER` is serialized with `"number": "15"` in the sample. This is a string representation inside a typed envelope; do not rewrite it as a JSON numeric literal unless a verified export uses that form.

`VARIABLE` references can appear as `returnTo` with `variableName`, or as `expression` values such as `$teste$`. These are not interchangeable.

## Compound nodes

The sample demonstrates `If` as a node with `children` and `branches`. A `capture` node is nested under the If's `children`.

Other compound structures (Loop, Error Handler, Else, etc.) need their own real export examples before exact serialization is generated.

## Package manifest

Observed package declaration:

```json
{
  "name": "String",
  "version": "5.12.6",
  "settingsAttributes": []
}
```

Treat `name` + `version` as a dependency identity. `settingsAttributes` may be package-specific and should be preserved even when empty.

## Properties

The sample includes:

- `botCodeVersion`
- `improvedNumberSupport`
- `timeout`
- `automationPriority`
- `runInChildWindow`
- `runInChildWindowMode`

These should be copied from a compatible baseline export unless the target environment's format is known.

## Safe serialization approach

1. Start from a known-good export created by the same Automation 360 generation/environment.
2. Preserve root-level defaults and metadata.
3. Use real exported templates for each action and package version.
4. Change only action-specific attributes and variable bindings.
5. Validate JSON syntax and semantic references.
6. Import into a non-production workspace and run a controlled test.
7. Re-export from AA and compare to discover canonicalization behavior.
