# Official sources and research notes

Research snapshot: 2026-11-05. Documentation is maintained by Automation Anywhere and can change. Re-check pages and Control Room package inventory before using exact versions.

## User-provided starting page

- Packages available in Automation 360 (user-provided): https://docs.automationanywhere.com/r/automation-360/cloud-viewing-packages#entry_0
- Current canonical page discovered during research: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-using-the-task-list/cloud-viewing-packages

## Package lifecycle and governance

- Packages overview and package management: https://docs.automationanywhere.com/r/automation-360/cloud-package-management
  - Packages are collections of actions, conditional statements, iterators, triggers, and variables.
  - Packages have multiple versions; Control Room controls availability/default/disabled versions.
  - Package usage API example: `POST /v2/packages/{name}/versions/usage`.
  - Package usage scanning covers Task Bots, API Tasks, and Processes.
  - Package version updates can affect parent/child bots sharing sessions.
- Packages available / platform compatibility matrix: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-using-the-task-list/cloud-viewing-packages
  - Action groups are version-specific.
  - Bot Creators select package versions per bot.
  - Platform compatibility (Windows/macOS) is listed per package.

## Command documentation

- String package: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-string-operation-command
- String Assign: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-string-operation-command/string-package-assign-action
- Number Assign: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-number-package/number-assign
- If package: https://docs.automationanywhere.com/r/automation-360/cloud-if-command
- Recorder package: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-recorder-command
- Recorder Capture: https://docs.automationanywhere.com/r/automation-360/cloud-using-recorder-action
- Task Bot package: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-taskbot-command
- Task Bot Run: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-taskbot-command/using-the-run-action
- Browser package: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-browser-command
- JSON utilities package: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-json-package
- JSON utilities release notes: https://docs.automationanywhere.com/r/automation-360/json-package-releases
- REST Web Services package: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-rest-web-service
- Error handler package: https://docs.automationanywhere.com/r/automation-360/cloud-error-handling-command
- Analyze package: https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-analyze-command

## Specific verified facts

### Package model
A package may expose Actions, conditional statements, iterators, triggers, and system/custom variables. A package can have multiple versions. A disabled package version can cause alerts on actions in existing bots.

### String Assign
The public documentation describes String > Assign as assigning or concatenating strings. The source field is optional in the UI and the destination string variable is selected. The docs describe `$var1$$var2$` concatenation and escaping a literal dollar sign as `$$`.

### If
The If package exposes If, optional Else if, and Else actions. The If documentation describes multiple condition types and a maximum of 32 conditions in a single If action. The exact serialized `attributes` shape must still be taken from a real export.

### Recorder Capture
Capture records a single interaction with a UI object. The documentation calls out Bot Agent/device registration and display configuration considerations. The serialized `UIOBJECT` payload is opaque and must not be fabricated.

### Task Bot Run
Run invokes child bots, supports repetition/delay and value passing/return. Parent and child bots must be in compatible workspace contexts; the docs warn about matching package versions for shared sessions. Task Bot variables can be configured as input/output/both/neither.

### JSON utilities
The JSON utilities package supports JSON sessions, node operations, dictionary conversions, validation, and ending sessions. From package version 1.11.0, the package was renamed from JSON to JSON utilities. The documentation notes that JSON `NULL` values are not supported when converting to AA Dictionary variables.

### REST Web Services
The package provides DELETE, GET, PATCH, POST, PUT and Get file stream actions. The docs describe authentication modes, headers, content types, credential handling, timeouts, output dictionary, file streaming, and TLS configuration. Sensitive values should be kept in Credential Vault/credential variables.

### Error Handler
The package documents Try, Catch, Finally, and Throw. Use these documented control-flow semantics, but obtain exact JSON serialization from a real export.

## Evidence discipline

The pages above document package behavior and action configuration, not a universal, complete Task Bot JSON file format. This skill deliberately labels serialization schemas as starter/inferred. A real Control Room export is required to establish exact field presence, ordering requirements, nested attribute structure, and version-specific encodings.


## Package catalog snapshot and official docs

- User-supplied Control Room response for `/v3/packages/package/list`: offset 0, 100 records, reported total 169, snapshot dated 2026-11-05. Only 100 records were present in the supplied payload.
- Official package overview: https://docs.automationanywhere.com/r/automation-360/cloud-package-management
- Official actions panel overview: https://docs.automationanywhere.com/r/automation-360/cloud-commands-panel
- Package/action documentation must be followed recursively from each package entry. The Control Room list response alone does not expose action names or serialized JSON contracts.
