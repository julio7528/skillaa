# Recorder package

**Package docs:** https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-recorder-command  
**Capture docs:** https://docs.automationanywhere.com/r/automation-360/cloud-using-recorder-action

Recorder captures interactions with application objects such as text boxes, buttons, tables, menus, radio buttons, combo boxes, check boxes, list views, links, trees, and tabs.

## Capture

The docs describe Capture as recording a single interaction (click, keystroke, or mouse movement) with a UI object.

Preconditions and caveats documented by AA include:
- Bot Agent installed and Windows device registered;
- device credentials configured;
- screen resolution / display scaling can affect object capture;
- prefer clicks over keyboard shortcuts where possible;
- avoid browser autofill when recording browser automation;
- dual-monitor display configuration can affect accuracy.

## Sample-derived serialized fields

The supplied export shows a `capture` node in package `Recorder`, with a `uiObject` value of type `UIOBJECT` and nested `uiObject` payload containing `blob`, `controlType`, `technologyType`, `browserType`, `criteria`, `isElevated`, plus `uiObjectWindow` of type `WINDOW` with an expression.

Treat the UI object payload as opaque. Never fabricate `blob` or selector criteria. Reuse a real captured object or ask the user to capture it in Bot Editor.
