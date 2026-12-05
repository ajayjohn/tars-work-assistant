<!-- Copyright 2026 Ajay John. Licensed under PolyForm Noncommercial 1.0.0. See LICENSE. -->

# TARS Extension Architecture

Status: design proposal for review.

This document defines a general extension model for TARS. The goal is to let
TARS use provider-specific tools, MCPs, templates, and workflow playbooks while
keeping the core framework vendor-agnostic and preventing plugin/workspace path
confusion.

## Goals

- Keep core TARS skills canonical and provider-agnostic.
- Let default commands such as `/maintain`, `/meeting`, `/briefing`, `/answer`,
  and `/create` discover relevant extensions without the user naming them.
- Support installable extensions distributed from the TARS GitHub repository.
- Support workspace extensions created or edited by the user.
- Let Claude build a workspace extension from vendor docs or tool specs when the
  user asks.
- Prevent any command from assuming plugin skills live in the workspace or
  extensions live in the plugin install path.
- Keep all persistence and side effects under the existing review gates and
  `tars-vault` write discipline.

## Non-goals

- Extensions are not peer replacements for core TARS skills.
- Extensions do not get automatic workspace write privileges.
- Extensions do not add slash commands in the first version.
- Extensions do not alter the core router directly.
- Extensions are not loaded from arbitrary paths.

## Core Idea

TARS should treat extensions as subordinate capability modules loaded by core
skills at explicit extension points.

Core skills still own workflow authority:

- `maintain` owns inbox, sync, archive, gaps, and review queues.
- `meeting` owns meeting ingestion and durable meeting persistence.
- `create` owns artifact planning, review, and companion-note creation.
- `answer` owns retrieval ordering and evidence standards.
- `briefing` owns schedule, tasks, memory, and re-entry synthesis.

Extensions provide provider-specific or domain-specific instructions that a core
skill may consult after it has already selected the workflow.

## Path Model

TARS must distinguish three roots at all times.

| Root | Meaning | Example contents |
|---|---|---|
| Plugin root | Installed TARS framework package | `skills/`, `commands/`, `mcp/tars-vault/`, hooks |
| Workspace root | User's local Markdown workspace | `memory/`, `journal/`, `_system/`, `extensions/` |
| Runtime cwd | Current Claude session folder | May equal workspace root, but must not be trusted by itself |

The active workspace root is the path recorded in `_system/install.yaml` as
`workspace_path`. TARS should never search the local machine to guess this
path after setup.

Claude exposes the current plugin install location through
`${CLAUDE_PLUGIN_ROOT}`. TARS may use this environment variable only for core
framework files such as hooks, command wrappers, scripts, and the local helper.
The plugin root is dynamic across Claude starts and must not be treated as
extension state.

Neither root should be inferred from the other.

Recommended extension locations:

```text
# Installed into the user's workspace and controlled by the user.
<workspace-root>/extensions/

# Runtime registry and enablement state.
<workspace-root>/_system/extensions.yaml
```

Rules:

- Core skills are loaded only from `<plugin-root>/skills/`.
- Extensions are loaded only from `<workspace-root>/extensions/`.
- Extension state is stored only in `<workspace-root>/_system/extensions.yaml`.
- The TARS GitHub repository may host curated extensions, but installing one
  copies it into the workspace extension root.
- Plugin releases must not rely on runtime extensions living under the plugin
  root.
- Workspace writes still go through `mcp__tars_vault__*`.
- Extension discovery must fail closed if workspace path resolution is
  ambiguous or mismatched.

## Extension Types

### Provider Adapter

Provider adapters translate a broad TARS capability into provider-specific tool
usage.

Examples:

- `meeting-recording.demo`
- `meeting-recording.acme-notes`
- `calendar.acme`
- `tasks.acme`
- `wiki.acme`

Example ids in this repository always use fictional providers (`acme`,
`demo`). Real provider names belong only in your own workspace extensions.

Provider adapters may describe:

- tool detection signals
- required and optional MCP tools
- argument conventions
- API limitations
- review-queue shape
- degradation behavior
- safety constraints

Provider adapters must not:

- bypass capability resolution
- bypass review gates
- directly write workspace files
- rename, create, update, or delete external provider data unless the core skill
  explicitly requested that side effect and the user approved it

### Workflow Extension

Workflow extensions add domain-specific playbooks under an existing core skill.

Examples:

- `maintain.inbox.meeting-notes-enrichment`
- `meeting.sales-discovery`
- `briefing.exec-weekly-review`
- `answer.customer-escalation-research`

Workflow extensions may add classification rules, review checklist items, and
specialized extraction guidance. They do not replace the parent workflow.

### Output Template Pack

Template packs add structures that `/create`, `/communicate`, or `/meeting` can
use when generating reviewed output.

Examples:

- board memo pack
- customer escalation pack
- product launch pack
- incident postmortem pack

Template packs may include markdown templates, style guidance, and companion
frontmatter defaults. Rendered artifacts still follow `/create`'s core review
and filing flow.

### Retrieval Pack

Retrieval packs provide scoped search bundles for domains that need consistent
evidence gathering.

Examples:

- customer health lookup
- release readiness lookup
- hiring-loop lookup

Retrieval packs describe which workspace tags, folders, capabilities, and
external sources are relevant. They do not change the global retrieval order
unless the parent core skill adopts the pack for the current request.

### Validation Pack

Validation packs add checks that `/lint` or `/maintain weekly` can surface as
review items.

Examples:

- CRM note completeness
- launch checklist drift
- support escalation hygiene

Validation packs produce findings. They do not auto-fix.

## Extension Manifest

Each extension directory should contain `extension.yaml`.

Example:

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
  - `scope: [conversations]` (messages, required): the only conversations the
    sweep may read. A messages provider without a scope fails validation, and
    the sweep skips anything outside it. The extension's instructions must say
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
```

The registry stores workspace-relative paths only. It must never store
plugin-root paths as extension paths.

## Mandatory Loading Pre-Flight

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

## Capability Resolution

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
provider flags (`supports_proposed`, `supports_heartbeat`, `scope`). With no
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

## Session Digest

`SessionStart` adds a digest of at most 1,200 characters: the workspace path,
each `activation: always` extension with its summary, the pre-flight rule, and
any hook errors recorded since the last session. Lines for `required` and
`fail_closed` extensions name the tools they govern, advisory skips since the
last session are counted, and a missing or stale install pointer prompts
`/doctor`. It no longer runs integration discovery.

## Install Pointer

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

## Resolver Contract

The local helper exposes extension-aware tools:

- `list_extensions`
- `resolve_extension`
- `read_extension`
- `validate_extension`
- `install_extension`
- `uninstall_extension` (needs `approved=true`): removes the registry entry,
  moves the folder to `archive/extensions/<id>-<date>/`, removes directories
  left empty, and drops the extension's fail-closed tool patterns from the
  install pointer at once
- `scaffold_extension`

These tools are owned by `tars-vault` because path safety is the central risk.

`resolve_extension` loads every match in `load`; several matches for a skill
are normal. `ambiguous` is true only for a `capability` or `provider` lookup
whose top two candidates tie, where one answer is needed. Its `always_on`
lists the enabled `activation: always` extensions with their summaries, the
same lines the SessionStart digest carries, for hosts that do not show hook
context.
Skills should not manually walk plugin and workspace extension folders.

`resolve_extension` should return only metadata plus safe relative entrypoint
references. `read_extension` should read a single approved file from one
resolved extension id.

## Creating Extensions On The Fly

When the user asks Claude to build an extension:

1. Core TARS routes to a future extension-authoring workflow.
2. Claude reads the provided tool specs or vendor docs.
3. Claude scaffolds a workspace extension under
   `<workspace-root>/extensions/<type>/<provider-or-domain>/`.
4. Claude writes an `extension.yaml`, `instructions.md`, and any optional
   contract files.
5. TARS validates the manifest and path boundaries.
6. The extension is disabled by default if validation has warnings, enabled if
   validation is clean and the user approves.
7. TARS records it in `_system/extensions.yaml`.

The first version can implement authoring as a `/maintain` or `/welcome`
subflow. A later version may add a dedicated extension command.

## Extension Catalog

The TARS GitHub repository can host reviewed extension sources under:

```text
extensions/
  provider-adapters/
  workflow/
  templates/
  retrieval/
  validators/
```

These are catalog sources, not plugin-runtime extensions. Installing one copies
or syncs it into `<workspace-root>/extensions/` and records it in
`_system/extensions.yaml`. Users can customize an installed extension in the
workspace, or install a second extension with a different id.

## Conflict Rules

| Conflict | Resolution |
|---|---|
| Same extension id installed twice in the workspace registry | Validation fails until one registry entry is disabled or removed |
| Two enabled workspace extensions match same provider with same confidence | Ask user to choose once and persist preference |
| Extension requests side effect disallowed by parent skill | Parent skill wins; side effect is blocked |
| Extension references a missing MCP tool | Degrade and surface missing capability |
| Extension path escapes allowed root | Validation fails |
| Extension tries to redefine a core command | Validation fails |
| Extension tries to replace a core skill | Validation fails |

## Review Queue Shape

Extensions should emit structured proposals, not final mutations.

Generic proposal fields:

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

The parent skill decides how to display, approve, persist, or discard the
proposal.

## Migration Plan

Phase 1: Architecture and registry

- Done: add this architecture.
- Done: add workspace-only extension path conventions.
- Done: add `_system/extensions.yaml` seed in new workspaces.
- Done: add extension directory validation.

Phase 2: Resolver

- Done: add `tars-vault` tools for listing, resolving, reading, validating,
  scaffolding, and installing extensions.
- Done: ensure resolver responses include root type: `workspace`.
- Done: add tests proving extension registry paths are workspace-relative and
  plugin-root paths are rejected.

Phase 3: Core skill integration

- Done: make extension pre-flight mandatory in core routing.
- Done: make maintain inbox/sync references explicitly run extension pre-flight
  before file scans or external drift checks.
- Done: add direct slash-command pre-flight reminders so command execution does
  not rely only on core routing.
- Done: add generic ownership enforcement for fail-closed workspace paths/tags
  and required/fail-closed provider tool bypass prevention.
- Update additional skill references as extension use cases emerge, but do not
  rely on individual skills for discovery.
- Keep extension loading behind mode-specific references to protect baseline
  context size.

Phase 4: Authoring workflow

- Add extension scaffolding and validation.
- Let users build workspace extensions from vendor specs or tool docs.
- Keep generated extensions disabled until validation and approval pass.

Phase 5: Catalog installation

- Publish first catalog extensions from the repository.
- Add catalog docs and release validation.
- Add install/update semantics that copy catalog extensions into the workspace.

## First Pilot

The first pilot should be a provider adapter under `meeting-recording`. It
should prove:

- provider-specific tools can be used without core skill vendor coupling,
- default commands discover the adapter automatically,
- output is review-only,
- workspace and plugin roots never collide,
- catalog-installed extensions behave the same as locally authored extensions.

A meeting-recording provider adapter is a good pilot after the extension
foundation exists, but this architecture should remain provider-neutral.
