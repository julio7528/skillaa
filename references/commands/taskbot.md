# Task Bot package

**Package docs:** https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-taskbot-command  
**Run action docs:** https://docs.automationanywhere.com/r/cloud-build/cloud-work-area/cloud-commands-panel/cloud-taskbot-command/using-the-run-action

The Task Bot package includes Run, Pause, and Stop actions.

## Run

The Run action invokes one or more child bots. The docs describe:
- repeated execution by count or duration;
- optional delay between repetitions;
- passing values to child bot variables;
- retrieving child bot outputs into a dictionary or mapped variables;
- parent and child workspace constraints;
- matching package versions for shared-session scenarios;
- child bot variables configured as input, output, both, or neither.

## Sample-derived serialization

The supplied export uses:
- `commandName: "runTask"`
- `packageName: "TaskBot"`
- attribute `taskbot` with `type: "TASKBOT"`;
- `taskbotInput` typed as `DICTIONARY`;
- `taskbotFile` typed as `FILE`, with a repository URI;
- `repeatOption` as `STRING`;
- `delayNextRepetition` and `continueOnError` as `BOOLEAN`.

These are observed values from one export. The exact enum values and nested serialization must be verified for the installed Task Bot package version. Do not assume `DO_NOT_REPEAT` is the only or always-valid repeat option.
