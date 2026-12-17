# Package governance and versioning

## Core model

Use this composite key:

`(packageName, packageVersion, commandName)`

Do not key an action only by its display label. Display labels may be localized or change independently from internal command identifiers.

## Control Room is authoritative for availability

Public docs describe packages and compatibility, but the target Control Room determines:
- which package versions are installed/available;
- which versions are enabled or disabled;
- which version is default;
- user/package RBAC availability;
- package usage across automations.

A package being listed in public docs does not prove it is installed or enabled in a specific tenant.

## Package Usage API

The official package management docs show:

`POST /v2/packages/{name}/versions/usage`

Example body:

```json
{
  "filter": {
    "operator": "eq",
    "field": "packageStatus",
    "value": "ENABLED"
  },
  "sort": [
    {
      "field": "packageVersion",
      "direction": "asc"
    }
  ],
  "page": {
    "offset": 0,
    "length": 100
  }
}
```

The documented response includes pagination and automation metadata such as `packageStatus`, `packageVersion`, `automationName`, `automationType`, `automationPath`, `updatedOn`, `updatedBy`, and `defaultVersion`.

Authenticate using the Control Room's supported authentication mechanism. Never hardcode tokens in this skill.

## Compatibility

Track at least:
- Automation 360 release / Control Room version;
- Bot Agent version;
- operating system/platform;
- package version;
- package status (enabled/disabled);
- default version;
- required permissions.

The public compatibility page provides platform-specific package availability (Windows/macOS). Check the latest page rather than freezing the matrix in prompts.

## Parent/child bot compatibility

The package management documentation calls out packages/actions for which shared global sessions require matching package versions between parent and child bots. Examples include Database Connect, Excel Advanced/Basic Open, FTP/SFTP Connect, JSON Start session, DLL Open, SharePoint Authenticate, AWS SageMaker Authentication, Amazon Bedrock Authenticate, Microsoft 365 Outlook Connect, Terminal Emulator Connect, Task Bot, and Python Script.

Do not assume every package must match in all situations; apply the documented constraint to shared-session scenarios.

## Upgrade policy

- Never auto-upgrade packages during bot editing.
- Build a dependency report before upgrades.
- Query Package Usage API or Control Room usage views to estimate impact.
- Compare action-level release notes.
- Preserve old versions in the catalog.
- Require import/run verification after an upgrade.
