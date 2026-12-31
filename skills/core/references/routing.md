# Routing Reference

Natural language is the primary product surface. Slash commands are stable
shortcuts for power users and tests.

## Routing order

1. If the active workspace is missing `_system/config.md` or
   `_system/install.yaml`, route to `welcome`.
2. If the local helper is unavailable or setup is failing, route to `doctor`.
3. Match the user's work intent before matching command syntax.
4. If workflow aliases exist in `_system/workflows.yaml`, use them only when
   they clearly match the request.
5. Determine the target skill and mode.
6. Run mandatory extension pre-flight:
   `list_extensions` → `resolve_extension(skill=<target>, mode=<mode>)` →
   `read_extension` for matches. Treat extension "When To Load" triggers as a
   contract against the current user-facing intent, then resolve capabilities
   declared by matched extensions before the target workflow begins.
7. If genuinely ambiguous, ask one bounded question.
8. If no route matches, use `answer`.

Match the most specific signal first. When several intents co-occur, handle
the primary one and offer the rest as a next step.

## Setup and connections

| They say | Route |
|---|---|
| "set up TARS", "continue TARS setup" | `welcome`, at the open step `setup_status` names |
| "connect my <tool> to TARS", "add a connection", "TARS can't see my <tool>" (calendar, mail, chats, tasks, ...) | `welcome` `--connect` |
| "let TARS read the <name> chat", "stop reading the <name> chat" | `welcome` `--connect`, the chat list (`messages.scope`) |
| "stop using <tool> with TARS" | `welcome` `--connect`, remove |
| "set up my people", "set up my focus areas", "tell TARS what it can't see" | `welcome`, that step |
| "refresh my board", "rebuild my board", "apply my board taps" | `board` |
| "set up my board" / "set up my schedules" | `board` setup / `welcome` `--setup-schedules` |
| "test my connections", "check my TARS install" | `doctor` |

"TARS can't see my mail" is about the connection, not a question for `answer`.
`/help`, `/doctor`, `/welcome` and the board all take the next setup step from
`setup_status`, so they give the same answer.

## Observed preferences

Read `_system/user-model.md` (`read_system_file`) once per session and use its
non-empty fields as soft defaults: output detail, and a tiebreaker when a
route is genuinely ambiguous. Declared settings (`read_setting`) and
`_system/working-agreement.md` win over observed preferences.

## Workflow-first help labels

Use these labels in `/help` and onboarding:

| Workflow | Skill |
|---|---|
| Open or refresh my board | board |
| Prepare my day or week | briefing |
| Catch me up | briefing |
| Process a meeting or rough notes | meeting |
| Remember this | learn |
| Find an answer | answer |
| Extract or manage tasks | tasks |
| Think through a decision | think |
| Generate non-obvious ideas | ideate |
| Draft a message | communicate |
| Create an artifact | create |
| Plan or review a focus area or initiative | initiative |
| Answer what's pending on me (questions, confirmations, proposals) | core (`references/pending.md`, `/pending`) |
| "Ask before tracking", "drop N", "N is handled" | core (`references/pending.md`) |
| Clean up stale or broken workspace state | lint / maintain |
| Connect a tool, or continue setup | welcome |
| Set up or diagnose TARS | welcome / doctor |
