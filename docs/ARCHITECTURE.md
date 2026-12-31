<!-- Copyright 2026 Ajay John. Licensed under PolyForm Noncommercial 1.0.0. See LICENSE. -->

# TARS 4.3.0 Architecture

This document describes the current framework architecture, which makes the local Markdown workspace authoritative, keeps Obsidian optional, and treats the AI harness as first-class product code.

**Version**: 4.3.0
**Release**: 2026-12-30 — see `CHANGELOG.md`

**Model**: Framework repository plus deployed Markdown workspace runtime, with optional Obsidian views

## Three operations (Karpathy framing)

TARS v3.2 makes the three-operations pattern explicit:

- **Ingest** — meetings, transcripts, inbox items, manual learning, live capture, and the sweep over connected sources and past sessions. Skills: `/meeting`, `/learn`, `/maintain` (sweep). See [CAPTURE.md](CAPTURE.md).
- **Query** — retrieval from workspace memory + journal + transcripts + integrations. Skills: `/answer`, `/briefing`, `/think`, `/initiative`.
- **Lint** — deterministic and LLM-assisted consistency checks over the workspace and its own telemetry. Skill: `/lint`. Runs nightly.

## System model

TARS operates directly on a local Markdown workspace and treats that workspace as the persistent runtime state. Obsidian can be enabled as an enhanced browser over the same files.

At a high level:
- the repository is the framework source, packaging logic, and documentation
- the workspace is the live operating environment where memory, journal entries, transcripts, and context live
- the local TARS helper (`tars-vault`) is the canonical write interface for workspace mutations; skills call its internal `mcp__tars_vault__*` tools and never raw file writes
- TARS-managed notes use schema-validated `tars-` properties and `tars/` tags
- Obsidian Bases provide optional live query surfaces instead of hand-maintained index notes
- Hooks (`SessionStart`, `PreToolUse`, `PostToolUse`, `PreCompact`, `SessionEnd`) enforce write discipline, capture session and skill telemetry, and mark every Claude session in `inbox/sessions/` so the sweep can digest the ones TARS did not capture live

Only skill metadata loads eagerly at session start. With 16 skills, the lightweight baseline stays small before deeper instructions are loaded on demand.

## Repository layout

The current framework source is centered on these directories:

```text
tars/
├── .claude-plugin/           Manifest and marketplace metadata
├── .claude/skills/           Obsidian helper skills used by the agent
├── .mcp.json                 Project defaults for MCP servers (incl. tars-vault)
├── mcp/tars-vault/           Local TARS helper (Python)
├── hooks/                    SessionStart / *ToolUse / PreCompact / SessionEnd scripts
├── skills/                   TARS protocol skills (16)
├── commands/                 Slash-command wrappers + README mapping
├── _views/                   Obsidian `.base` query definitions
├── templates/                Note templates, office outlines, system file seeds (`system/`), the board page (`board/`)
├── scripts/                  Deterministic stdlib-only maintenance and validation utilities
├── tests/                    Validators and regression tests
├── docs/                     User and developer guides (architecture, build, capture, settings, hosts)
├── build-plugin.sh           Supported packaging entrypoint
├── requirements.txt          No required third-party deps for first setup
├── requirements-search.txt   Optional semantic-search deps: fastembed, sqlite-vec
├── CLAUDE.md                 Live agent operating rules
├── README.md
├── CHANGELOG.md
└── CONTRIBUTING.md
```

The framework currently ships 16 skills, 17 slash-command wrappers, and deterministic scripts.

## Deployed workspace layout

`/welcome` produces a workspace with this shape:

```text
_system/
  config.md
  integrations.md
  alias-registry.md
  taxonomy.md
  kpis.md
  schedule.md
  extensions.yaml
  guardrails.yaml
  maturity.yaml
  housekeeping-state.yaml
  activity-ledger.yaml
  schemas.yaml
  changelog/
  backlog/issues/
  backlog/ideas/

_views/
  *.base

memory/
  people/
  vendors/
  competitors/
  products/
  initiatives/
  decisions/
  org-context/

journal/YYYY-MM/
contexts/
  products/
  artifacts/
  YYYY-MM/
extensions/
inbox/pending/
inbox/processed/
archive/transcripts/YYYY-MM/
archive/inbox/YYYY-MM/
archive/tasks/YYYY-MM/
tasks/
templates/
scripts/
```

Key runtime notes:
- `memory/` stores durable entity knowledge
- `journal/` stores dated outputs such as meeting notes and briefings
- `contexts/` stores deep reference material and generated artifacts
- `extensions/` stores workspace-installed provider adapters, workflow playbooks,
  template packs, retrieval packs, and validation packs
- `inbox/` is raw intake, not durable knowledge by itself
- `archive/transcripts/` preserves transcript text for future lookup and verification
- `_system/activity-ledger.yaml` is a tiny derived state capsule for startup and adaptive briefing
- `tasks/` is the current task-note location; legacy `memory/tasks/` remains readable

## Runtime layers

### Interface layer

Users can work through natural language or explicit commands. The command layer remains intentionally thin:
- `/welcome`
- `/briefing`
- `/meeting`
- `/tasks`
- `/learn`
- `/answer`
- `/think`
- `/communicate`
- `/initiative`
- `/create`
- `/lint`
- `/maintain`

Each command simply routes into the corresponding skill protocol.

### Protocol layer

The `skills/` directory is the behavioral core of the framework:
- `core` defines routing, write discipline, review gates, and persistence rules
- `meeting` handles transcript processing, matching, journaling, nuance capture, and follow-through
- `briefing`, `tasks`, `learn`, `answer`, `think`, `communicate`, `initiative`, `create`, `lint`, `maintain`, and `welcome` cover the rest of the user-facing workflows

The framework uses one core skill and thirteen user-invocable skills. Resource files such as `skills/think/manifesto.md`, `skills/meeting/resources/nuance-pass-prompt.md`, and `skills/communicate/references/text-refinement.md` load only when a workflow needs them.

### Write interface layer

The `mcp/tars-vault/` Python local helper sits between every skill and the workspace. It exposes internal `mcp__tars_vault__*` tools that:
- enforce the `tars-` frontmatter prefix and `_system/schemas.yaml` validation on every write
- reject unknown tool arguments before dispatch, so misshaped calls fail visibly instead of silently dropping data
- fail closed when no real workspace can be resolved, and block writes when `_system/install.yaml` records a different workspace path
- protect managed system paths (`_system/`, `_views/`, `archive/`, root `index.md`) from direct create/update/move/archive calls outside internal maintenance flows
- chunk appends at 40KB so large transcripts land cleanly
- separate living notes (current truth, rewritten in place) from records (dated, append-only); refuse `append_note` and dated headings on living notes, and offer `update_section`, `replace_text`, `rename_note`, `merge_notes`, `supersede_note`, `refresh_hub`, `snapshot_notes`, `detect_overlap` and `plan_note_migration` (see `docs/KNOWLEDGE-MODEL.md`)
- keep prior versions in `_system/backups/` (latest 3 per note, 90 days), log every change to `_system/changelog/`, and refresh the keyword index on every write
- treat a missing `_system/schemas.yaml` as an error and warn on `tars-` keys outside a note's schema
- maintain an in-process alias-registry cache with mtime invalidation
- validate wikilinks before writes
- move notes while preserving wikilinks (Organization Engine primitive)
- wrap `scripts/scan-secrets.py` for pre-write secret classification
- read system files through `read_system_file`, with YAML parsed into structured data and traversal blocked
- classify files and detect near-duplicates for the Organization Engine
- resolve capabilities from extension `provides`, then `_system/integrations.md` preferences, then `_system/tools-registry.yaml`, returning `resolution` (`resolved`, `unresolved`, `ambiguous`)
- read and write installation settings in `_system/settings.yaml` through `read_setting` and `write_setting` (one key at a time, type-checked, comments kept)
- run lint's scanners inside the helper (`lint_scan`), so unattended lint needs no shell access to the plugin folder, and record lint's and maintain's run state in the protected `_system/housekeeping-state.yaml` through `housekeeping_state` (only the sections they own)
- parse every YAML file (frontmatter, system files, manifests, registry, settings) with one stdlib reader, `yaml_lite`, shared with the hooks
- resolve and read workspace-installed extensions from `extensions/` through
  `_system/extensions.yaml`
- enforce fail-closed extension ownership for workspace paths and tags before
  mutating notes, preventing externalized capabilities from silently falling
  back to local Markdown
- expose FTS5 + semantic retrieval + deterministic rerank
- expose navigation tools (`workspace_map`, `context_gaps`, `entity_timeline`, `context_bundle`, `archive_candidates`) for bounded context packs without making a database mandatory

### Hooks layer

Hooks under `hooks/` are stdlib-only Python scripts wired via `hooks/hooks.json` and `.claude/settings.json`:
- `SessionStart` — add a session digest (workspace, always-on extensions, pre-flight rule, recent hook errors, search-index drift; at most 1,200 characters), read `_system/activity-ledger.yaml` for concise workspace-state guidance, and suppress repeated housekeeping notices through `_system/install.yaml.acknowledged_notices`
- `PreToolUse` — block unsafe helper writes, native writes into paths or tags
  owned by fail-closed extensions, and direct provider MCP calls governed by
  required/fail-closed extensions until the extension instructions have been
  read to the end
- `PostToolUse` — emit workspace-write telemetry, flag the session as captured
  live after a helper write, record `skill_invoked` for TARS skills, and record
  successful extension loads for provider-bypass enforcement
- `SessionStart`, `PreCompact` + `SessionEnd` — write and close this session's
  marker in `inbox/sessions/` (found through the install pointer from any
  folder) and record `session_start` / `session_compact` / `session_end`
- `InstructionsLoaded` — telemetry on skill load plus active-skill state for
  extension enforcement

Hook implementation errors exit 0, but successful `PreToolUse` policy checks can
deny unsafe tool calls with a plain reason.

### Retrieval layer

Hybrid retrieval, built by `scripts/build-search-index.py` and served from `mcp/tars-vault/src/tars_vault/search_index.py`:
- Tier A: SQLite FTS5 over `memory/**` — keyword / BM25 on structured entity notes
- Tier B: FTS5 + `sqlite-vec` vector search over `journal/**`, `archive/transcripts/**`, `contexts/**` using `BAAI/bge-small-en-v1.5` (384-dim) via FastEmbed
- Search results carry `nature`, `superseded`, `last_confirmed` and `as_of`; superseded notes and `archive/` (except transcripts) are excluded unless asked for
- The `rerank` tool ranks living notes above records, applies a recency boost to records, and reads BM25 scores as lower-is-better
- Index is incremental (SHA-256 content hash in `_system/search-index-state.json`) and bounded to a 10-minute run

### Integration layer (provider-agnostic)

`_system/integrations.md` is a capability-preference map over the core vocabulary (calendar / tasks / focus-areas / email / messages / meeting-recording / sessions / documents / project-tracker / wiki / people-directory / scheduler). `_system/tools-registry.yaml` is discovered state with a 24-hour TTL, built in-process by `refresh_integrations` (or `scripts/discover-mcp-tools.py`) from the session's tools and the provider catalog shipped with the helper. Enabled extensions that declare `provides` win over both; see `docs/EXTENSIONS.md`.

Every skill resolves integrations through `mcp__tars_vault__resolve_capability(capability=…)` and uses whatever MCP tool the registry returns. No hardcoded server names anywhere.

### Extension layer

TARS supports provider adapters, workflow extensions, template packs, retrieval
packs, and validation packs as subordinate modules loaded by canonical core
skills at explicit extension points. The design keeps plugin skills and
framework code in the dynamic plugin root, while all installed extensions live
under the recorded workspace root. Curated extensions hosted in the TARS GitHub
repository are installed into the workspace before use.

Extensions can also declare ownership of capabilities, workspace paths, tags,
and provider tools. Advisory ownership only informs routing; required ownership
blocks provider bypasses until the extension is loaded; fail-closed ownership
also blocks local workspace writes to owned paths/tags. This lets default
commands use third-party tools without turning TARS itself into a
vendor-specific framework or mixing plugin and workspace paths. See
[EXTENSIONS.md](EXTENSIONS.md) for the path model, manifest contract, registry,
resolver tools, and enforcement rules, and
[CONNECT-YOUR-TOOLS.md](CONNECT-YOUR-TOOLS.md) for how a user connects a tool.

### Office output layer

`/create` orchestrates office output but does NOT render. Rendering delegates to Anthropic's first-party skills — `pptx`, `docx`, `xlsx`, `pdf`, `web-artifacts-builder`. `/create`'s responsibilities:
1. content structuring as reviewable markdown first
2. brand pointer passing (path to a `tars-brand: true` note)
3. data-source resolution via integrations
4. companion-note creation (`mcp__tars_vault__create_note` after render completes)
5. workspace filing under `contexts/artifacts/YYYY-MM/`
6. telemetry (`artifact_generated`)

TARS ships zero office-rendering Python libraries. The `templates/office/` folder holds structural outlines only.

### State and schema layer

`_system/` is the canonical runtime control plane:
- `schemas.yaml` defines allowed TARS note shapes (`tars-blocked-by` on tasks; freshness is computed by the `freshness` tool, never stored; `tars-brand` / `tars-draft-status` on context-artifacts; full companion-note super-set)
- `alias-registry.md` resolves names and alternate forms
- `integrations.md` records capability preferences (v3.1 format, `tars-config-version: "2.0"`)
- `extensions.yaml` records enabled workspace-installed extensions and their
  workspace-relative paths
- `tools-registry.yaml` is the auto-discovered live tool roster (24h TTL)
- `guardrails.yaml` drives secret and negative-sentiment scans, including common Slack, GitHub, Stripe, Twilio, SendGrid, Google, OpenAI, and Anthropic token patterns
- `housekeeping-state.yaml` + `maturity.yaml` track maintenance cadence and live hydration counts
- `activity-ledger.yaml` caches last-use, intake, stale-initiative, overdue-task, active-set, and gap signals derived from Markdown
- `install.yaml` stores workspace identity, plugin version, scheduler preference, and notice acknowledgments
- `telemetry/YYYY-MM-DD.jsonl` captures skill invocations, workspace writes, retrieval hits, durability / accountability signals
- `backlog/` stores framework issues and user improvement ideas
- `search-index-state.json` + `search.db` hold the hybrid retrieval state

These files are part of the workspace state, not separate background documentation.

### View layer

`_views/` contains live `.base` files for common operational questions:
- active tasks
- recent journal activity
- stale memory
- inbox backlog
- transcript archive coverage
- people, initiatives, vendors, products, competitors, and decisions

These bases replaced `_index.md` as the primary query surface. They reduce drift because they are computed from note properties rather than manually maintained.

### Template layer

`templates/` contains canonical note shapes for TARS-managed content:
- people, vendors, competitors, products
- initiatives and decisions, org-context
- meeting journals, unified `briefing.md` (daily | weekly mode), wisdom notes
- transcript and companion notes
- unified `backlog-item.md` (issue | idea mode)
- `brand-guidelines.md` with `tars-brand: true` for render-skill consumption
- `office/` — 8 structural content outlines for `/create`

### Script layer

`scripts/` holds deterministic utilities that support the skills and release workflow. The active set is stdlib-only (optional deps wrapped in `try/except ImportError` with fallback parsers): schema validation, secret scanning, health checks (including flagged-content and frontmatter-prefix sub-checks), archival (memory + workflow staleness, v3.2), sync / hydration, search-index builder, wikilink fixers, telemetry rollup (v3.2), MCP tool discovery, capability classifier, version bump, plugin validation, and packaging.

## Critical behavior changes in v3

The TARS v3 rebuild introduced the most important architectural changes in the framework:
- live bases replace `_index.md` files when Obsidian mode is enabled
- raw transcript text is preserved as part of the searchable system
- tasks and durable memory are reviewed before persistence (since 4.x, clear tasks and plain facts are saved without asking and stay reversible)
- name resolution uses aliases, workspace search, and user confirmation instead of flat replacements only
- maintenance state, schemas, and guardrails live in `_system/`
- the active runtime structure is centered on the workspace and `_system/` seeds

## Where the main parts came from

`CHANGELOG.md` has the full history. In short: 3.1 brought hooks, the local helper,
capability resolution and hybrid search; 3.2 the install record, safe wikilinks and
weekly maintenance; 3.5 validation inside the helper; 3.6 compact skill cards with
references loaded on demand; 3.7 workspace extensions and their enforcement; 4.0 the
sweep, settings, living notes and records; 4.1 the owner queue; 4.2 the board; 4.3 run
modes, typed questions and guided setup.

## Core workflows

### Onboarding

`/welcome` scaffolds the workspace, optionally enables Obsidian views, writes system files, captures user context, and configures schedules.

### Meeting processing

`/meeting` follows a strict sequence:
1. resolve meeting date and title, using calendar context when available
2. draft the meeting journal entry
3. propose tasks that pass the accountability gate
4. propose durable memory updates that pass the durability gate
5. archive the transcript in a queryable transcript note linked back to the journal entry

### Answer and retrieval

`/answer` searches in this order:
1. memory — keyword (`mcp__tars_vault__fts_search`) over `memory/**`
2. FTS5 over workspace (Tier A)
3. tasks
4. journal + transcripts — semantic + FTS hybrid (`mcp__tars_vault__semantic_search`)
5. transcript archive fallback (raw transcript text when summaries lack detail)
6. integrations (via capability resolution)
7. external search only when necessary

The hybrid retrieval layer means TARS can answer paraphrased questions against journal and transcript prose without relying on exact keyword matches, while keyword search still dominates on structured entity notes where FTS wins.

### The day board

The board is a private page in the owner's Claude account, not a server. Three parts
share the work:

- **The helper** (`board`) composes documents from the workspace and what a run
  prepared, applies taps, and keeps history. It makes no network calls.
- **A run** (`skills/board/`) reads the sources, writes the helper's files into the
  page's database and reads the taps back.
- **The page** (`templates/board/index.html`) shows the documents and records taps.
  It contains no personal data itself.

A run has one of five modes: `morning`, `light`, `taps`, `check`, `rebuild`. It lists
its sources without opening anything, and `board(action="decide")` compares that
listing with the last one. When nothing is new, the run ends there. Each prepared item
carries a fingerprint of its evidence, so an unchanged item keeps its text and only
changed documents are written again. What the owner closed stays closed until a new
request arrives. See [BOARD.md](BOARD.md).

## Release and packaging model

The supported release packaging path is the repository-root [build-plugin.sh](../build-plugin.sh). It packages the v3 framework, helper skills, templates, system files, and scripts into `tars-cowork-plugin/`.

The packaged plugin is intentionally slimmer than the repository, but it should describe the same architecture and behaviors. Release documentation must stay aligned with the repository source, the packaged README, and `.claude-plugin/plugin.json`.
