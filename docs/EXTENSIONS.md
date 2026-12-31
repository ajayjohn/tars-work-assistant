<!-- Copyright 2026 Ajay John. Licensed under PolyForm Noncommercial 1.0.0. See LICENSE. -->

# TARS Extensions

An extension teaches TARS how one of your tools works, or adds a playbook to one
of its workflows. It is a small folder in your own workspace: a manifest and
plain instructions. TARS loads it by itself when the work calls for it.

To connect a tool, you do not need this page: say "connect my <tool> to TARS",
or read [CONNECT-YOUR-TOOLS.md](CONNECT-YOUR-TOOLS.md). This page is the
reference for how extensions work and for writing one by hand.

## Principles

- Core skills stay in charge. An extension adds instructions to a workflow; it
  never replaces a skill, adds a command, or changes routing.
- Core skills name no product. What is particular to a tool lives in an extension.
- An extension may not write to the workspace on its own. Its results go
  through the same review as everything else.
- A new connection starts off and read-only. It turns on after a passed test and
  your yes. Changing anything in a tool needs a separate yes each time.
- No password, key or token belongs in an extension.

## Where things live

| Root | Meaning | Contents |
|---|---|---|
| Plugin root | The installed TARS package | `skills/`, `commands/`, `mcp/tars-vault/`, hooks |
| Workspace root | Your Markdown workspace | `memory/`, `journal/`, `_system/`, `extensions/` |
| Runtime cwd | The folder of the current Claude session | May be the workspace; never trusted by itself |

- Extensions load only from `<workspace-root>/extensions/`, and are recorded in
  `<workspace-root>/_system/extensions.yaml`. Core skills load only from the
  plugin. Neither root is guessed from the other.
- The workspace root is `workspace_path` in `_system/install.yaml`. TARS never
  searches the computer for it.
- Claude exposes the plugin's location as `${CLAUDE_PLUGIN_ROOT}`. It changes
  between versions and is never used for extensions.
- When the workspace path is unclear or does not match, loading fails closed.

## Building a connection

Setup and `/welcome --connect` use these steps. The helper does the parts that
must be exact.

1. **Read the tool.** Claude reads the tool's own descriptions, or a command's
   help text: what lists, what opens one item, how dates and paging work, and
   which calls change something. The last kind is left out.
2. **Write it, off.** `scaffold_extension` with a `capability` and `tools` (and
   `scope` for chats) creates the folder, a valid manifest, the skills that
   should load it, and an instruction outline for that capability. It refuses to
   turn a connection on at this point.

   ```text
   scaffold_extension(extension_id="tidepost", name="Tidepost",
     capability="email", tools=["*__tidepost_list", "*__tidepost_open"])
   ```
3. **Complete the instructions.** The outline has five parts: Tools, Listing,
   Scope, Test, Never. Claude fills in the exact arguments, the date format and
   what a cut-off answer looks like.
4. **Test it.** One small read, such as "count today's messages, headers only".
   You see the count and say whether it is right.
5. **Record the result and turn it on.** `validate_extension` with
   `test_result="passed"` and `enable=true`. Without a passed test it refuses.
   The registry keeps the time and the outcome, never what was read.

A later failed test is recorded and shown by `/doctor` and the board. It does
not switch a working connection off: you decide.

`scaffold_extension` without `tools` writes an empty extension of any type, for
the playbooks and packs below.

### Capabilities with an outline

`calendar`, `tasks`, `focus-areas`, `email`, `messages`, `meeting-recording`,
`documents`, `project-tracker`, `wiki`, `people-directory`.

## Extension types

| Type | What it adds | Examples |
|---|---|---|
| `provider-adapter` | How one tool serves a capability: detection, arguments, limits, what to do when it fails | `meeting-recording.demo`, `tasks.acme` |
| `workflow` | Rules, checklists and extraction guidance for one kind of work inside a core skill | `meeting.sales-discovery` |
| `template-pack` | Structures for `/create`, `/communicate` or `/meeting` | board memo, incident review |
| `retrieval-pack` | Which tags, folders and sources matter for one kind of question | release readiness |
| `validation-pack` | Extra checks that `/lint` or the weekly review can report; never fixes by itself | launch checklist drift |

An adapter never bypasses capability resolution or review, and never writes
workspace files. Example ids in this repository are always fictional (`acme`,
`demo`, `tidepost`). Real product names belong only in your own workspace.

## Manifest

Each extension folder holds an `extension.yaml`:

```yaml
id: meeting-recording.demo
name: Demo Meeting Recording Adapter
version: "1.0.0"
tars_extension_version: "1"
type: provider-adapter
status: enabled

capabilities:
  - meeting-recording

activation: matched          # or "always"; always requires `summary`
summary: >-                  # at most 400 characters; shown in the session digest
  Fetch recordings and transcripts from the demo recorder; review-only.

applies_to:                  # skill -> modes; empty modes means every mode
  maintain: [inbox, sync]
  meeting: []

provides:                    # capability -> tool patterns this extension serves
  meeting-recording:
    tools:
      - "mcp__demo_recording__*"

provider:
  name: demo-recording
  detection:
    server_name_patterns:
      - "demo-recording"
    tool_name_patterns:
      - "list_meetings"
      - "get_transcript"
      - "get_meeting_assets"

owns:
  capabilities:
    - meeting-recording
  provider_tools:
    - "mcp__demo_recording__.*"
  enforcement: required

entrypoints:
  instructions: instructions.md
  tool_contract: tool-contract.yaml
  review_schema: review-schema.yaml

safety:
  requires_review: true
  may_write_workspace: false
  may_mutate_external_provider: false
```

Required fields:

- `id`
- `name`
- `version`
- `tars_extension_version`
- `type`
- `capabilities`
- `applies_to`
- `entrypoints.instructions`
- `safety.requires_review`

Optional `owns` fields let an extension declare the state and provider surface
it governs:

- `capabilities` — capability names owned by the extension, such as `tasks` or
  `meeting-recording`
- `workspace_paths` — workspace-relative glob patterns such as `tasks/**`
- `tags` — a tag glob or a list of tag globs such as `tars/task`
- `provider_tools` — provider MCP tool patterns such as `mcp__acme_tasks__.*`
- `enforcement` — `advisory`, `required`, or `fail_closed`

Unknown `owns` keys produce a validation warning, not an error.

Other optional fields:

- `activation` — `matched` (default) loads the extension only when the
  resolver matches it; `always` matches it for every skill and lists it in the
  session digest. `always` requires `summary`.
- `summary` — one line of at most 400 characters.
- `provides` — `{capability: {tools: [patterns]}}`. Capability resolution uses
  these patterns first (see below), and the provider-bypass guard treats them
  like `owns.provider_tools`. A capability entry may also declare:
  - `supports_proposed: true` (tasks): the provider has a private proposed view.
    The sweep and live capture stage candidates there as well as in the
    owner's `proposals` queue; promotion still needs the owner's approval.
    The proposed view must be visible to the owner only.
  - `supports_heartbeat: true` (tasks): the sweep records a heartbeat there
    after each run.
  - `scope: [conversations]` (messages, required): conversations the sweep may
    read. A messages provider without a scope fails validation. The
    `messages.scope` setting adds to this list; the sweep skips anything that is
    in neither, and with both empty it reads no chats. The extension's instructions must say
    how to scope the provider's search to those conversations: a message
    search is never called without at least one scoping filter. When the
    search cannot name a conversation, scope by participants (for the owner's
    chat with themself, sender and recipient both set to the owner's address).
    A capture extension should also follow the sweep's watermark pattern
    (`docs/CAPTURE.md`, "No gaps, no rereads"): list oldest first, record
    decided ids, and treat a hand-filled folder as a folder source. Its
    instructions should state a `window_days` default: how far back to read a
    source that has no watermark yet (triage reports `no_watermark: true`).
    Without one, the sweep uses the `sweep.default_window_days` setting (7).
    When a sender filter returns every chat the sender shares with the owner,
    the instructions should say to search per sender and keep only in-scope
    chats with `triage(kind="chat", allow=[...])`.
- `applies_to` accepts three forms: a list of skills (`[maintain, meeting]`), a
  skill-to-modes map (shown above), or the older `{skills: [...], modes: [...]}`
  form. In every form modes rank matches but never exclude one: an extension
  that matches the skill but not the mode is still returned, with a lower score.

Tool patterns may be exact names, globs (`mcp__acme_tasks__*`), a bare ending
(`*__list_tasks`) for connectors whose server prefix is an opaque id, or a
regular expression. Skill names are matched case-insensitively with any
`plugin:` namespace removed.

The manifest is intentionally small. Extension-specific details belong in
referenced files so TARS can load only the relevant pieces.

## Registry

`_system/extensions.yaml` is the workspace-local registry. It records enabled
extensions and install provenance.

Example:

```yaml
version: "1"
extensions:
  meeting-recording.demo:
    enabled: true
    source: catalog
    root: workspace
    path: extensions/provider-adapters/meeting-recording.demo
    installed_version: "1.0.0"
  meeting-recording.acme-notes:
    enabled: true
    source: local
    root: workspace
    path: extensions/provider-adapters/meeting-recording.acme-notes
    installed_version: "0.1.0"
    last_test: passed
    last_test_at: "2027-03-04T09:12:00+00:00"
```

`last_test` and `last_test_at` come from `validate_extension`. Whether an
extension is on is decided here, not by `status` in its manifest. The registry
stores workspace-relative paths only. It must never store
plugin-root paths as extension paths.

## Loading pre-flight

Core routing and direct slash-command execution must surface applicable
extensions before a target skill's main workflow begins. Extension loading is a
framework pre-flight, not optional per-skill behavior. Command wrappers include
this requirement explicitly so direct slash commands do not depend solely on
core routing context.

Every `SKILL.md` and every command wrapper carries the same pre-flight block
between `<!-- tars:preflight -->` markers; the canonical text lives in
`skills/core/references/preflight.md` and `tests/validate-preflight.py` keeps
the copies identical (`--sync` rewrites them). Scheduled runs use
`templates/scheduled-run-prompt.md`, which repeats the same rule.

Required order:

1. Select the target skill and mode.
2. Call `mcp__tars_vault__resolve_extension` with the skill and mode. It
   returns every match (`matches`), the ids to read (`load`), the top match
   (`selected`), and any `ambiguous` or `invalid` entries.
3. Read every id in `load` with `mcp__tars_vault__read_extension`. Large
   instructions are paged: pass `offset` and continue until `complete` is true.
   An extension counts as loaded only when its instructions file has been read
   from start to end.
4. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on
   `resolution` (`resolved`, `unresolved`, `ambiguous`).
5. A subagent brief either includes the loaded extension instructions or states
   that the main agent makes every provider call.
6. Apply extension guidance under the parent skill's non-negotiables and
   surface review output through the parent skill's normal review queue.

This pre-flight keeps token cost bounded: resolver calls use compact registry
and manifest metadata, and full extension instructions are loaded only for
matched extensions.

## Capability resolution

`mcp__tars_vault__resolve_capability` answers "which tools serve capability X
in this session?" in this order:

1. Enabled extensions whose `provides` names the capability. One provider is
   `resolved`; two or more are `ambiguous`.
2. Preferences in `_system/integrations.md` (`preferred`, `fallback`,
   `required`).
3. The integration registry `_system/tools-registry.yaml`, built by
   `mcp__tars_vault__refresh_integrations` from the tools in the current
   session and the provider catalog shipped with the helper. More than one
   connected server for a capability is `ambiguous`.

Results keep `status: ok|error` and add `resolution`, plus any declared
provider flags (`supports_proposed`, `supports_heartbeat`, `scope`). For
`messages`, `scope` is the extension's list and the `messages.scope` setting
together. With no
extension, `sessions` resolves to the helper's built-in `session_digest`
(hooks mark every session). `scheduler` follows the same order; there is no
host-specific fallback or expiry timer, and jobs come from the `schedule`
setting through `scheduled_jobs`. Older capability names
are accepted as aliases (`documentation` → `wiki`, `communication` →
`messages`, `office-docs` and `file-storage` → `documents`).

The core vocabulary is: `calendar`, `tasks`, `focus-areas`, `email`,
`messages`, `meeting-recording`, `sessions`, `documents`, `project-tracker`,
`wiki`, `people-directory`, `scheduler`.

Optional capability, provided only by an extension: `availability`. Its
instructions tell the agent how to read the owner's away periods (from booking
mail, calendar blocks or anything else) as
`[{kind, start, end, zone?, destination?, confidence?}]`, ISO dates inclusive.
Briefing, weekly review and task review pass them to the helper's `away_plan`
and follow `skills/briefing/references/away.md`: a header line, times in the
zone being read, items due while away flagged (never rescheduled), 1:1 clashes
suggested, preparation before departure and catch-up after return, half
capacity on travel days. The sweep never turns trip logistics into tasks.

A capability that resolves is reachable, not proved. `setup_status` keeps the
two apart: it calls a connection working only after a successful test or read.

## Session digest

`SessionStart` adds a digest of at most 1,200 characters: the workspace path,
each `activation: always` extension with its summary, the pre-flight rule, and
any hook errors recorded since the last session. Lines for `required` and
`fail_closed` extensions name the tools they govern, advisory skips since the
last session are counted, and a missing or stale install pointer prompts
`/doctor`. It no longer runs integration discovery.

## Install pointer

When `/welcome` scaffolds a workspace with `register_install=true`, the helper
writes `~/.tars/install.json` (override with `TARS_INSTALL_POINTER`). It holds
only `workspace_path`, `plugin_version`, `written_at`, and the provider tool
patterns of `fail_closed` extensions. Hooks and the helper use it when neither
`TARS_VAULT_PATH` nor the working directory identifies a workspace, so
scheduled runs and sessions started elsewhere still find the workspace. With no
workspace found at all, calls to those fail-closed provider tools are denied.
Workspaces created before the pointer existed are registered by `/doctor`
(`runtime_info` with `register_install=true`), which writes the pointer only
when the folder's install record names that same folder.

## Enforcement

Extension loading is backed by generic enforcement, not only prompt guidance.

### Provider Bypass Guard

`PreToolUse` watches MCP provider tools declared in `owns.provider_tools` or
`provides.*.tools`. Detection patterns under `provider.detection` only score
matches; they never gate calls. If an enabled extension declares
`enforcement: required` or `enforcement: fail_closed`, direct provider calls are
denied until `mcp__tars_vault__read_extension` has read that extension's
instructions to the end in the current session. The guard applies whatever
skill is active. A pattern that is only a tool-name ending shared by more than
one connected server is not enforced, because it cannot say which server it
means.

This prevents a command from calling a provider MCP directly while skipping
the extension's contract.

### Native Write Guard

`PreToolUse` also checks the host's own `Write`, `Edit`, `MultiEdit`, and
`NotebookEdit` tools. A native write into a path or tag owned by a
`fail_closed` extension is denied, so ownership cannot be bypassed outside the
helper.

### Hook Errors

Hooks never fail a session. Internal errors are written to telemetry and to
`_system/extension-runtime.json`, and reported once in the next session digest.

### Capability Ownership Write Guard

`tars-vault` checks enabled extension ownership before mutating workspace
state. When an extension declares `enforcement: fail_closed`, writes to owned
`workspace_paths` or owned `tags` are rejected by:

- `create_note`
- `write_note_from_content`
- `append_note`
- `update_frontmatter`
- `archive_note`
- `move_note`

This prevents split-brain state when a capability has been externalized. For
example, a `tasks.acme` extension can own `tasks/**`, `archive/tasks/**`,
and `tars/task`; local task writes then fail loudly instead of silently landing
in Markdown.

### Runtime Acknowledgement

`InstructionsLoaded` records the active skill and `read_extension` records
loaded extension ids in `_system/extension-runtime.json`. The file is derived
runtime state and can be rebuilt by simply loading the relevant extension again.

### Enforcement Levels

| Level | Meaning |
|---|---|
| `advisory` | Listed in the digest and loaded by the pre-flight, never blocked. A provider call made before the extension is loaded goes through, but the agent is told to load it before using the result, and the skip is counted in the next session digest. Use it for guidance whose omission lowers quality but cannot leak data or split state; scope and privacy rules need `required`. |
| `required` | Provider MCP calls governed by the extension are blocked until the extension is loaded. |
| `fail_closed` | Provider MCP calls are blocked until load, and local writes to owned workspace paths/tags are rejected. |

Extensions should be invisible in normal user interaction unless:

- an extension is missing and the workflow cannot proceed,
- an extension has ambiguous provider matches,
- an extension requests a side effect requiring approval,
- or the user asks to inspect/manage extensions.

## Helper tools

| Tool | What it does |
|---|---|
| `list_extensions` | Every extension, whether it is valid and on, and its last test |
| `resolve_extension` | Which extensions a skill and mode should load |
| `read_extension` | One extension's instructions, or another file it declares, in pages |
| `scaffold_extension` | Creates a new one, off |
| `validate_extension` | Checks the manifest, records a test, turns it on |
| `install_extension` | Copies an existing extension folder into the workspace |
| `uninstall_extension` | Needs `approved=true`. Removes the registry entry, moves the folder to `archive/extensions/<id>-<date>/`, and drops its fail-closed tool patterns from the install pointer at once |
| `setup_status` | Each connection's state, with the phrase to say next |

These live in the helper because path safety is the central risk. Skills never
walk extension folders themselves.

`resolve_extension` loads every match in `load`; several matches for a skill
are normal. `ambiguous` is true only for a `capability` or `provider` lookup
whose top two candidates tie, where one answer is needed. Its `always_on` lists
the enabled `activation: always` extensions with their summaries, for hosts
that do not show hook context.

## Sharing an extension

An extension folder can be kept in a repository and copied with
`install_extension`. The copy in your workspace is the one that runs, and it is
yours to change. Remove anything private first: chat names, people, addresses.

## Conflicts

| Conflict | What happens |
|---|---|
| Two enabled extensions serve one capability | Resolution is `ambiguous`; you are asked which to use |
| An extension asks for a side effect its skill does not allow | The skill wins; the effect is blocked |
| A tool it names is missing | The source is reported as not read, and the work goes on |
| Its path leaves `extensions/` | Validation fails |
| Its folder is there but not registered | It is listed as invalid until you install it |

## What an extension hands back

Proposals, not finished changes:

```yaml
extension_id: meeting-recording.demo
parent_skill: maintain
mode: inbox
proposal_type: external_enrichment
confidence: high
source_refs: []
proposed_changes: []
requires_user_choice: false
blocked_by: []
manual_steps: []
```

The skill that loaded it shows, saves or drops each one.
