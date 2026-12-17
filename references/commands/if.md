# If package

**Official documentation:** https://docs.automationanywhere.com/r/automation-360/cloud-if-command

Purpose: control execution based on conditions.

## Documented actions

- If
- Else if (optional)
- Else

## Documented condition families

The official If page lists condition families such as Application, Boolean, File, Folder, Number, String, Window, and other environment-specific conditions. Consult the live documentation for the complete current list.

- A single If action supports up to 32 conditions.
- Best practice: clear/precise conditions and explicit Else / Else If handling for alternate paths.

## Sample-derived JSON details

The supplied export shows:
- `commandName: "if"`
- `packageName: "If"`
- a `children` array for nested actions;
- `branches` array;
- condition data in an outer attribute named `condition`;
- conditional metadata `type: "CONDITIONAL"`, `conditionalName: "stringVariable"`, `packageName: "String"`;
- nested condition attributes named `variable`, `operator`, `value`, `matchCase`, and `isIgnoreCarriage`.

These names and shapes are evidence from one supplied export only. Do not generalize to every condition type or package version.

## Serialization caution

Get real exports for:
- If with String condition;
- If with Number condition;
- If with Boolean condition;
- multiple conditions with AND;
- multiple conditions with OR;
- Else If;
- Else;
- nested If.
