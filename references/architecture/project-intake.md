# Project intake

Run this before generating the first bot of a project, and once per new project. It is five questions. The point is not to block work: **"we don't have one" is a valid, expected answer** — record it as undefined and move on. What must not happen is inventing a convention silently and leaving the user to discover it in a code review.

## The questions

**Always ask. Never skip the intake, and never only print it.** Listing the questions in the closing message of a turn does not count as asking: the user has to be given a way to answer. Ask through the interactive question tool (`AskUserQuestion` in Claude Code), right after the scaffold runs, before any other step, so the answer is a click or a short typed line.

How to ask:

- The tool takes at most four questions per call, so ask in two calls: questions 1–4 in the first, question 5 in the second. Do not drop or merge a question to fit.
- Each question offers clickable options built from the examples below, plus **"Não temos"** and **"Vou perguntar ao cliente"**. Free text ("Other") is always available, so a custom convention or a repository file id can be typed in directly.
- The answer may come from the user or from their client. Accept both. When the user picks "Vou perguntar ao cliente", record that item as **pendente — aguardando cliente** in `.claude/rules/coding-standards.md`, use the stated default meanwhile, and re-ask that one item (only that one) once the user comes back with the client's answer.
- A framework answer of "sim" without the JSON or file id is not complete: ask for the export in the next message.

Give an example with each question so the answer is cheap to give.

1. **Framework for the main bot.** Is there a standard skeleton every main/orchestrator starts from? If yes, ask for the exported JSON or its repository file id, not a description.
2. **Framework for a subtask.** Same question for child bots. These are usually different: a subtask tends to carry logging and error handling, a main tends to carry configuration, run control and reporting.
3. **Variable naming.** Prefixes by type or by direction, casing, language. Example of what an answer looks like: `s` for string, `n` for number, `t` for table, `i`/`o` for input/output, camelCase after the prefix.
4. **Task and subtask naming.** How bots are named and how the folder maps to the name. Example: `MAIN_<Process>` for the orchestrator, `<SYSTEM>_<Action>` for a reusable child, folder named after the system.
5. **Input and output naming.** How a bot's own parameters are named, and whether the convention differs from internal variables. Example: inputs `i<Name>`, outputs `o<Name>`, configuration `vConfig_<Name>`, results `vResult_<Name>`.

## What to do with the answers

Write them into the project, never only into the conversation:

- A framework that exists is saved as a file in the repository (`Automations/Templates/<Name>.framework.json`) and applied to every generated bot, filling its placeholders — author, description, the markers that say where the bot's own steps go — rather than copying them through.
- A convention that exists goes into `.claude/rules/coding-standards.md` as a table, and the generator follows it.
- A convention that does **not** exist is recorded as such, in the same file, with a line saying it is undefined and can be filled in later. Then pick a defensible default, state in the reply which default you used, and keep it consistent across the project.

Mark each item in that file with its status: **definido** (and who answered: usuário or cliente), **indefinido** ("Não temos"), or **pendente — aguardando cliente**.

Re-ask when the user says the standard changed, or when a second project starts. Do not re-ask on every bot.

## Project artifacts to generate

Alongside the bots and the tooling, create:

```
CLAUDE.md
.claude/
  rules/
    architecture.md
    coding-standards.md
    testing.md
    security.md
```

| File | What goes in it |
|---|---|
| `CLAUDE.md` | What the project is, the repository layout, how to run the tooling, and a pointer to each rules file. Short: it is read on every session |
| `architecture.md` | The modular layout (`Commons/<System>`, process folders), what belongs in a main versus a child, the frameworks in use and where their template files live |
| `coding-standards.md` | The five intake answers as tables, each marked defined or undefined, plus the serialization rules that bite: variables live in `expression` and never in `string`, `taskbotFile` takes a `repository:///` URI, package versions are resolved from the Control Room |
| `testing.md` | How a bot is checked before it is called done: `validate_bot.py` and its self-test, the dry-run, the read-back after upload, and the plain statement that none of it proves the bot runs |
| `security.md` | Credentials only from `.env`, never a token in chat, in a commit or in a log; `.env`, the deploy state and `Actions/` outputs ignored by version control; deploy and execution are separate operations and the agent does not run bots |

Keep each file short enough to be read in full. These are rules, not documentation of the Control Room: the API detail belongs in this skill's references, and the files should link there rather than repeat it.
