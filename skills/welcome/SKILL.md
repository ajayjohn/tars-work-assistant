---
name: welcome
description: 'First-run workspace setup and setup changes. Use when the user says "set up TARS", "welcome", "initialize TARS", "continue TARS setup", "set up my schedules", "bootstrap".'
user-invocable: true
triggers:
  - first run
  - "setup"
  - "onboarding"
  - "set up my schedules"
  - "welcome"
  - "initialize TARS"
  - "bootstrap"
  - "continue TARS setup"
help:
  purpose: |-
    Create or update the user's portable TARS workspace. The first-run path
    asks only essential questions, uses the local TARS helper to create the
    workspace, and verifies the canonical workspace before saying setup is complete.
  use_cases:
    - "Set up TARS"
    - "Bootstrap my workspace"
    - "Continue deferred setup: `/welcome --continue-setup`"
    - "Enable Obsidian later: `/welcome --enable-obsidian`"
    - "Disable Obsidian dependency: `/welcome --disable-obsidian`"
    - "Enable scheduled jobs: `/welcome --setup-schedules`"
    - "Relocate a moved workspace: `/welcome --relocate`"
    - "Change persona later: `/welcome --change-persona`"
  scope: setup,bootstrap,onboarding,welcome,initialize
---

# Welcome

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

This is the only setup path for TARS. A first-time user should finish with a
verified workspace and a first useful demo in a few short, multiple-choice
prompts. Setup needs a model that follows multi-step tool protocols exactly:
short prompts, deterministic tool calls, explicit verification, no
architectural improvisation.

## Which path

- `_system/config.md` or `_system/install.yaml` missing: **first-run setup**.
- Both present: say "TARS is already set up for {user_name}. Run a health
  check, continue setup, or change settings?" and offer: 1. Health check,
  2. Continue setup, 3. Change persona, 4. Enable or disable Obsidian,
  5. Cancel. Never overwrite identity, memory, journal, integrations or
  schedules unless the user picks a focused mode.
- A flag or matching phrase: the **focused mode** (below). Focused modes never
  rerun first setup.

## Workspace contract

One portable Markdown workspace holds all user-visible TARS state: `_system/`,
`memory/`, `journal/`, `contexts/`, `inbox/pending/`, `inbox/processed/`,
`archive/`, `templates/`, `scripts/`, `index.md`; Obsidian mode adds `_views/`
in the same folder. Never create generic product-management folders. The inbox
is the `inbox/pending/` folder; never create `INBOX.md`, `MEMORY.md`,
`PEOPLE.md` or `INITIATIVES.md` (durable records live in `memory/`
subfolders).

## First-run setup

The steps are a true sequence.

1. **Location.** Say:

> "TARS stores everything in one local workspace folder. Markdown files are
> plain text files you can open in any text editor. You can zip the workspace
> later to back up your setup and data."

   Show the Claude-selected folder (`{cwd}`), the active TARS workspace, and
   the recommended default `~/Documents/TARS Workspace`, then ask: "Where
   should TARS create the workspace? Choose the active folder, the Documents
   default, or provide another folder." If the chosen folder differs from the
   one the local TARS helper can write, stop rather than create it in the
   wrong place. If the active path is under `~/.claude` with no install
   record, warn and recommend the Documents default. Ask whenever path
   confidence is below 80%.
2. **Identity.** Always ask (never skip it on first run):

> "What should TARS know to personalize setup?
> - Your name:
> - Role/title:
> - Company or team:
> - Time zone (press enter to use this computer's: {system time zone}):"

3. **Persona.** "Which best matches your role? Pick the closest; you can change
   it later." 1. Product Leader (`product-leader`), 2. Sales / Customer-Facing
   (`sales-customer-facing`), 3. Delivery / Project Manager (`delivery-pm`),
   4. Data Science / Analytics Lead (`data-science-lead`), 5. Architect / Staff
   Engineer (`architect-staff-eng`), 6. Support / Operations Lead
   (`support-ops-lead`), 7. Engineering Manager (`engineering-manager`),
   8. None of these match (no persona key).
4. **Mode.** Ask:

> "How do you want to use this workspace now?
> 1. Claude-first Markdown workspace (recommended)
> 2. Obsidian browsing over the same workspace
>
> If you don't know what Obsidian is, leave it disabled. You can turn it on
> later. In Obsidian mode, this same TARS workspace is also an Obsidian vault."

   Option 1 is `headless`, option 2 `obsidian`.
5. **Create.** Call the helper exactly once:

   ```text
   mcp__tars_vault__scaffold_workspace(
     workspace_type="<headless|obsidian>", user_name="<name>",
     user_role="<role/title>", company="<company/team>",
     persona="<persona key>", timezone="<IANA zone; omit for the system's>",
     register_install=true, overwrite=false)
   ```

   `register_install=true` records the install pointer so hooks and the helper
   find the workspace from any folder. The helper also writes
   `_system/settings.yaml` with time zone, name and role; every other setting
   keeps its default (`read_setting` shows them). If the helper returns an
   error, explain it in plain language and stop.
6. **Verify.** `read_note` on `index.md`, `_system/install.yaml` and
   `_system/config.md`, and check the scaffold result reports
   `memory_path: "memory"`, `inbox_path: "inbox/pending"`,
   `index_path: "index.md"`. Any failure: say setup is incomplete and what
   failed. Never say the workspace is ready before this passes.
7. **Reply.** Keep it this short; the next move is a demo, not reading:

```markdown
## Workspace Ready

TARS is set up in `{workspace_path}`.

- `index.md`: cheat sheet created
- `memory/`: durable context folders ready
- `inbox/pending/`: drop-zone ready for transcripts, PDFs, reports, email threads, decks, screenshots, exports, and rough notes

Slash commands are optional. You do not need to remember them; natural language works just as well.

| Shortcut | Natural-language example |
|---|---|
| `/maintain inbox` | "Process everything in my inbox" |
| `/meeting` | "Process this meeting transcript" |
| `/learn` | "Remember that Alex owns onboarding" |
| `/help` | "What can TARS do?" |

### See it on your board

I can keep a private page with your day, who is waiting on you and what you
promised. It works on your phone. Say "set up my board".

### Try this now

Paste or upload a meeting transcript, PDF/report excerpt, email thread, or rough notes.
I will preview what TARS can extract into memory candidates, journal notes, and
tasks before saving anything.

Or drop files into `inbox/pending/` and say: "process inbox".

You can continue setup later with `/welcome --continue-setup` or by saying
"continue TARS setup".

TARS is ready whenever you want to process something.
```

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

Detail for each: `references/focused-modes.md`; schedules:
`references/schedules.md`.

- `--continue-setup` ("continue TARS setup", "finish setup", "add
  integrations", "add people", "add initiatives"): one menu of deferred
  modules from `_system/maturity.yaml`; run only the chosen one (brand
  context starts from `templates/brand-guidelines.md`).
- `--enable-obsidian` (optional `--keep-views`) and `--disable-obsidian`:
  switch the browsing mode in place; data never moves.
- `--relocate`: the folder moved. Update only the recorded path.
  Do not re-scaffold, re-ask onboarding questions, or rewrite `_system/config.md`.
- `--change-persona`: update only persona-derived fields and confirm "Persona changed from X to Y.
  Existing identity, memory, schedule, and integrations were left untouched."
- `--setup-schedules` ("set up my schedules"): register the runs in the
  `schedule` setting through `scheduled_jobs` and the `scheduler` capability.

## Gotchas

- The board is offered once, after the first demo or in `--continue-setup`. It
  needs its own yes (`skills/board/references/setup.md`), because it puts
  summaries on a private page in the owner's Claude account.
- Do not recommend `/briefing` as a starter action in a brand-new workspace;
  briefings become useful once there is memory, meetings, tasks, or a
  connected calendar or tasks source.
- Do not end setup with an open-ended "what's on your mind?"; guide the user
  into the first demo.
- Never auto-persist memory or tasks during the first demo; it is a preview.
- Do not recommend namespaced command syntax; plain slash commands or natural
  language. Slash commands are shortcuts, never requirements.
- No long directory listing in the final reply.
