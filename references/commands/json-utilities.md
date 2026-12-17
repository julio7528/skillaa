# JSON utilities package

**Official documentation:** https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-json-package  
**Release notes:** https://docs.automationanywhere.com/r/automation-360/json-package-releases

Purpose: extract, parse, validate, and manipulate JSON data; convert JSON strings and dictionaries; navigate node paths.

## Documented workflow

1. Start a JSON session.
2. Use JSON actions against that session.
3. End the session.

## Documented actions

- Start session
- Add node value
- Convert Dictionary to JSON
- Convert JSON to Dictionary
- Get node list
- Get nodes
- Get node value
- Update node value
- Validate
- End session

From package version 1.11.0, the package was renamed from JSON to JSON utilities.

Important documented limitation: JSON `NULL` values are not supported when converting JSON data into AA Dictionary variables; empty string is a supported alternative in the described conversion case.

No exact action JSON serialization is asserted here. Obtain exports for each action/version.
