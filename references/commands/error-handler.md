# Error handler package

**Official documentation:** https://docs.automationanywhere.com/r/automation-360/cloud-error-handling-command

Documented actions:
- Try
- Catch
- Finally
- Throw

Purpose: handle exceptions and define alternate execution when a bot encounters abnormal conditions. The docs describe placing normal task actions in Try, recovery actions in Catch, and cleanup (for example, disconnecting a database session) in Finally.

Use the exact semantics and supported nesting from the official docs. Do not invent exported node layout. Collect known-good exports for Try/Catch/Finally/Throw and nested combinations.
