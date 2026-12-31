<!-- Copyright 2026 Ajay John. Licensed under PolyForm Noncommercial 1.0.0. See LICENSE. -->

# TARS Catalog

TARS is a persistent executive assistant framework built around a local Markdown workspace. Obsidian is optional as a richer viewer. It is designed for senior knowledge workers who need continuity across meetings, decisions, tasks, stakeholder context, and long-running initiatives.

## Executive summary

TARS addresses three chronic problems in modern knowledge work:
- context decays faster than people can rehydrate it
- meeting follow-through is inconsistent and hard to audit
- strategic work is often detached from the evidence trail that produced it

TARS solves those problems by treating the workspace as a structured operating system rather than a pile of notes. It combines durable memory, transcript-backed retrieval, task review gates, optional live views, and maintenance workflows so the assistant stays useful over time instead of becoming another capture layer that drifts out of date.

For Obsidian users, the same workspace can be opened as a vault. The product term remains workspace because headless and Obsidian users share the same files and data model.

## What makes TARS different

TARS is intentionally opinionated about how a long-lived assistant should work:
- Markdown files and YAML frontmatter are the native runtime
- the local TARS helper (`tars-vault`) is the write path for managed workspace changes
- the harness is kept lean and layered, so the assistant loads routing first and detailed workflow logic only when needed
- `.base` files are optional Obsidian views over the same workspace
- transcript archives are first-class retrieval assets
- `inbox/pending/` is the bulk intake surface for transcripts, PDFs, decks, docs, screenshots, exports, and rough notes
- clear tasks and plain facts are saved without asking and stay reversible; unclear tasks, decisions and judgements about people wait for a yes
- extensions are installed into the user's workspace, so provider-specific
  adapters and reusable playbooks stay outside the core plugin runtime
- schemas, guardrails, aliasing, and maintenance state live in `_system/`

The result is a framework that is stable for months-long use, especially when the workspace accumulates hundreds or low-thousands of journal entries, transcripts, and memory notes and the harder problem becomes time drift rather than raw file count.

## Core capabilities

### Daily operating loop

TARS can assemble an adaptive briefing from:
- calendar context
- tasks and deadlines
- people context
- initiatives and decisions
- inbox backlog
- system health signals

The same `/briefing` workflow also handles re-entry after time away, sparse-intake periods, and drift-aware orientation when the workspace has gone stale.

### Meeting-to-execution pipeline

TARS turns a meeting transcript into:
- a meeting journal entry
- proposed tasks with clear ownership
- proposed durable memory updates
- preserved transcript notes linked to the journal record

### Inbox-to-memory pipeline

TARS also works when the input is not a clean meeting transcript. Users can drop many files into `inbox/pending/` and say "process inbox" or run `/maintain inbox`. TARS inventories the folder, classifies each item, routes transcripts to meeting processing, routes docs and articles to wisdom/context extraction, routes task-heavy notes to task review, and keeps source records in `inbox/processed/` or archive paths. If the active Claude environment cannot read a file type directly, TARS keeps a companion note and asks for extracted text instead of pretending the file was processed.

### Persistent memory

TARS maintains structured notes for:
- people
- products
- initiatives
- decisions
- vendors
- competitors
- organizational context

### Retrieval with evidence

The answer workflow searches memory first, then journal, then transcript archives, then integrations. This lets TARS answer both summary questions and detailed “what exactly was said?” questions without collapsing everything into prose summaries.

### Time-aware navigation

TARS maintains a tiny derived state capsule, `_system/activity-ledger.yaml`, and helper navigation tools that summarize workspace shape without turning Markdown into a database product. This is what lets SessionStart and `/briefing` notice long gaps, stale initiatives, overdue work, or missing intake quickly.

### Strategic and communication workflows

TARS supports structured strategic analysis, stakeholder-aware drafting, focus-area planning, and artifact creation while grounding those outputs in what the workspace already knows. Thinking runs in a stance you choose (facilitator, partner, or do it for me); methods come from two catalogs served a few at a time; a pressure test proposes changes and applies none until accepted; the room gives each voice an incentive and labels simulated stakeholders; the forge ends hardened, killed, or clearer; review lenses run in parallel and the main agent triages their findings. Requirements documents and options papers draw their facts from the workspace. Every thinking session keeps an append-only log that survives interruption.

### Workspace extensions

TARS can load workspace-installed extensions through explicit extension points
owned by core workflows. Extensions cover provider adapters, workflow playbooks,
template packs, retrieval packs, and validation packs. They live under
`extensions/` in the user's workspace and are tracked by
`_system/extensions.yaml`; the plugin root remains reserved for canonical TARS
skills, commands, hooks, and helper code.

Curated extensions hosted in the TARS repository are catalog sources. Installing
one copies it into the workspace before use, which keeps the same runtime model
for catalog-provided and user-authored extensions. Core workflows still own
review gates and persistence, so extensions can propose behavior without
bypassing TARS safety rules.

### Persona-driven cold start (v3.2)

Onboarding is built around seven role personas — Product Leader, Sales / Customer-Facing, Delivery / PM, Data Science Lead, Architect / Staff Engineer, Support / Ops Lead, Engineering Manager. Each persona seeds role-aware briefing layout, BLUF level, default analysis mode, review-gate strictness, and starter taxonomy tags so the day-1 briefing is useful instead of empty.

Fast setup captures only the essentials. Deferred setup can be resumed with `/welcome --continue-setup` or "continue TARS setup" and is also suggested in the Daily Digest/help until completed or dismissed.

### Wikilink discipline (v3.2)

Every wikilink TARS writes is formed via the local helper’s `format_wikilink` tool, which normalizes smart quotes, sanitizes Obsidian-illegal characters, and resolves canonical names through the alias registry + workspace file lookup. Write tools and a pre-write hook reject any `[[…]]` containing forbidden characters. A retroactive `fix-wikilinks --repair-broken` mode classifies broken legacy links into `auto_safe` / `needs_review` / `unresolvable`, with apply-only-on-safe semantics.

### Self-improvement loop (v3.2)

A single weekly scheduled job (`weekly-maintenance` in the `schedule` setting, registered with "set up my schedules") runs unattended, rolls up telemetry, groups backlog issues, runs `/lint --actions`, surfaces user-model and workflow-alias proposals from `/learn patterns`, runs the workspace-side curator (memory staleness 90d, workflow staleness 60d, persona-drift 30d with cooling-off windows), and writes everything to a numbered review queue at `inbox/pending/weekly-review-YYYY-MM-DD.md`. Nothing is auto-applied. The user reviews on next session.

Archival is active-set management, not blind cleanup. TARS protects pinned notes, durable decisions, org context, active initiatives, and active-task references, while routing reviewed material into typed archive folders such as `archive/transcripts/`, `archive/inbox/`, and `archive/tasks/`.

## Who it is for

TARS is best suited to:
- executives with meeting-heavy schedules
- product and operations leaders managing many parallel initiatives
- chiefs of staff and strategic operators
- senior ICs who need continuity across decisions, context, and follow-through

It is less useful if you want a generic note-taking plugin without disciplined structure or if you do not want the assistant to maintain long-lived context.

## Why teams adopt it

The practical value usually shows up in four places:
- shorter time-to-context before meetings
- higher action-item accountability after meetings
- better recall of why decisions were made
- less duplication when answering recurring internal questions

The framework is opinionated on purpose. It prefers reliable persistence and auditable retrieval over frictionless but sloppy capture.

## Packaging and release shape

The public framework includes:
- skill protocols
- slash-command wrappers
- canonical templates
- system defaults
- workspace extension architecture and helper tools
- live views
- deterministic maintenance scripts
- documentation for setup, architecture, release, and contribution

For release and packaging details, see [BUILD.md](BUILD.md).
