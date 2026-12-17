# Typed value registry (observed)

| Discriminator | Observed payload | Notes |
|---|---|---|
| STRING | `string` or `expression` | Literal vs expression form must be preserved |
| NUMBER | `number` | Supplied sample encodes number as string `"15"` |
| BOOLEAN | `boolean` | JSON boolean |
| VARIABLE | `variableName` | Variable reference |
| FILE | `string` | Example repository URI |
| TASKBOT | `taskbotInput`, `taskbotFile` | Nested typed values |
| UIOBJECT | `uiObject`, `uiObjectWindow` | Opaque recorder metadata |
| WINDOW | `expression` | Window variable/expression |
| CONDITIONAL | `conditionalName`, `packageName` | Conditional provider/type |

The schema is extensible because Automation 360 may expose additional value types. Do not reject or discard unknown types during import/edit; mark them unresolved and preserve them.
