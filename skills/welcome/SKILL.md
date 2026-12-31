---
name: welcome
description: 'Sets up TARS and connects your tools. Use when the user says "set up TARS", "connect my calendar to TARS", "TARS can''t see my mail", "add a connection", "continue TARS setup", "set up my schedules".'
user-invocable: true
triggers:
  - first run
  - "setup"
  - "onboarding"
  - "welcome"
  - "initialize TARS"
  - "bootstrap"
  - "set up TARS"
  - "continue TARS setup"
  - "connect my <tool> to TARS"
  - "TARS can't see my <tool>"
  - "add a connection"
  - "set up my people"
  - "set up my focus areas"
  - "tell TARS what it can't see"
  - "set up my schedules"
help:
  purpose: |-
    Create the user's portable TARS workspace, connect and prove their tools,
    and end on a filled board. Stops and resumes at any step.
  use_cases:
    - "Set up TARS"
    - "Connect a tool: `/welcome --connect`"
    - "Continue setup: `/welcome --continue-setup`"
    - "Enable or disable Obsidian: `/welcome --enable-obsidian`, `/welcome --disable-obsidian`"
    - "Enable scheduled jobs: `/welcome --setup-schedules`"
    - "Relocate a moved workspace: `/welcome --relocate`"
    - "Change persona later: `/welcome --change-persona`"
  scope: setup,bootstrap,onboarding,welcome,initialize,connect
---

# Welcome

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

The only setup path for TARS: short, multiple-choice prompts, exact tool calls,
every result checked. It needs a model that follows multi-step tool protocols.

## Which path

- `_system/config.md` or `_system/install.yaml` missing: **step 1** below.
- A flag or matching phrase: that **focused mode**.
- Otherwise call `mcp__tars_vault__setup_status`, show what is done in one line,
  and go on from its `next`: say what that one step gives, ask its one question,
  and mention "skip" and "stop here". Not a menu of all open steps. When `finished`, offer a health check, a new
  connection, or a changed setting. Never redo a finished step, and never
  overwrite a setting, note, extension or schedule that is already there.

## The path

Stop after any step; `setup_status` finds the place again from what exists, so
nothing is ticked by hand. For each step say what it gives. When the user skips
one, say what they lose (its `without` text), then `setup_status(action="skip",
step)`; "don't ask again" is `dismiss`.

Read a step's file before you say anything about that step.

| Step | Do |
|---|---|
| 1. Basics | below |
| 2. Tools, 3. prove each one | `references/connections.md` |
| 4. Build what is missing | `references/build-connection.md` |
| 5. People and chats, 6. focus areas, 7. what TARS cannot see | `references/connections.md` |
| 8. Board, then schedule | `skills/board/references/setup.md`; one yes each, then the first run |
| 9. Finish | on the filled board: what works, what is skipped, how to change it |

**Quick start.** Someone who only wants to paste notes needs steps 1 and 8.

## Step 1: basics

1. **Location.** Say:

> "TARS stores everything in one local workspace folder. Markdown files are
> plain text files you can open in any text editor. You can zip the folder to
> back it up."

   Show the Claude-selected folder (`{cwd}`), the active TARS workspace and the
   default `~/Documents/TARS Workspace`, and ask which to use. If the choice
   differs from the folder the local TARS helper can write, stop. If the active
   path is under `~/.claude` with no install record, recommend the default. Ask
   whenever you are not sure of the path.
2. **Identity.** Always ask: "What should TARS know to personalize setup? Your
   name, role or title, company or team, and time zone (enter keeps this
   computer's: {system time zone})."
3. **Persona.** "Which is closest to your role? You can change it later."
   Product Leader (`product-leader`), Sales / Customer-Facing
   (`sales-customer-facing`), Delivery / Project Manager (`delivery-pm`), Data
   Science / Analytics Lead (`data-science-lead`), Architect / Staff Engineer
   (`architect-staff-eng`), Support / Operations Lead (`support-ops-lead`),
   Engineering Manager (`engineering-manager`), or none (no key).
4. **Create**, exactly once:

   ```text
   mcp__tars_vault__scaffold_workspace(
     workspace_type="headless", user_name="<name>", user_role="<role/title>",
     company="<company/team>", persona="<persona key>",
     timezone="<IANA zone; omit for the system's>",
     register_install=true, overwrite=false)
   ```

   On an error, explain it in plain language and stop.
5. **Verify.** `read_note` on `index.md`, `_system/install.yaml` and
   `_system/config.md`; the result must report `memory_path: "memory"`,
   `inbox_path: "inbox/pending"` and `index_path: "index.md"`. Any failure: say
   setup is incomplete and what failed. Never say ready before this passes.
6. **Reply**, this short:

```markdown
## Workspace Ready

TARS is set up in `{workspace_path}`.

- `index.md`: cheat sheet created
- `memory/`: durable context folders ready
- `inbox/pending/`: drop-zone ready for transcripts, reports, email threads and notes

How do you want to go on?

1. **Connect my tools** (recommended): calendar, mail and the rest, then a board with your real day.
2. **Try this now**, without tools. Paste or upload a meeting transcript, PDF/report excerpt, email thread, or rough notes.
   I will preview what TARS can extract into memory candidates, journal notes, and
tasks before saving anything. Or drop files into `inbox/pending/` and say "process inbox".

You can stop here and say "continue TARS setup" any time. Plain words always
work; slash commands are optional.
```

After a preview, offer the board once ("set up my board"), then the tools.

## When the helper is unavailable

Stop; never create files or folders by hand. Say, without raw tool names:

```markdown
I can't safely finish TARS setup because the local TARS helper is not connected.

This helper creates and checks the workspace in the background. This is not an
Obsidian, calendar, task, email, or chat issue. Those integrations are optional.

Please make sure the TARS plugin is enabled, restart Claude, and run `/doctor`
or ask "check my TARS install." Then run `/welcome` again.
```

## Focused modes

Detail: `references/focused-modes.md`; schedules: `references/schedules.md`.

- `--connect` ("connect my <tool> to TARS", "TARS can't see my <tool>", "add a
  connection"): steps 2 to 4 for that one tool, then back to what they were doing.
  Read `references/connections.md` first. When this session has no tool for it, read
  `references/build-connection.md` too **before you answer**, also for a tool you never
  heard of: do not ask whether the name is a typo. Recommend one route, name the
  hand-over (export or paste) as what works today, and say it counts as working only
  after a small test read they confirm.
- `--continue-setup` ("continue TARS setup", "finish setup"): the open steps.
- `--enable-obsidian` (optional `--keep-views`), `--disable-obsidian`: browse the
  same folder in Obsidian, or stop. "If you don't know what Obsidian is, leave it disabled."
- `--relocate`: the folder moved. Update only the recorded path.
  Do not re-scaffold or re-ask setup questions.
- `--change-persona`: update only persona-derived fields. "Persona changed from X to Y.
  Existing identity, memory, schedule, and integrations were left untouched."
- `--setup-schedules` ("set up my schedules"): register the `schedule` setting.

## Gotchas

- A connection is Working only after a small real read the user confirmed.
  Seeing a tool in the session is not proof.
- No password, key or token is ever typed in chat or written to the workspace.
- The board needs its own yes: it puts summaries on a private page in the
  owner's Claude account.
- Preview only during the first demo; never save memory or tasks from it.
- Do not recommend `/briefing` as a starter action, name raw tools, use
  namespaced commands, or end with "what's on your mind?".
- Never create generic product-management folders, `INBOX.md`, `MEMORY.md`,
  `PEOPLE.md` or `INITIATIVES.md`. The helper creates the whole layout.
