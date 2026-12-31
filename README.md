<!-- Copyright 2026 Ajay John. Licensed under PolyForm Noncommercial 1.0.0. See LICENSE. -->

# TARS

TARS turns a local Markdown workspace into a persistent Claude assistant for meetings, memory, tasks, briefings, strategic thinking, and stakeholder communication.

**Start with the board.** It is one private page with what needs you today, who is waiting on you, what you promised, and drafts ready for you to send. Tap things off on your phone or computer; TARS does the bookkeeping. After setup, say "set up my board" ([docs/BOARD.md](docs/BOARD.md)).

TARS is built around a few core ideas:
- The local Markdown workspace is the data model. Obsidian is optional and can be enabled later as a visual browser.
- The local TARS helper (`tars-vault`) is the required guardrail layer for workspace writes. It ships with the plugin and runs locally.
- The AI harness is treated as product code: lean always-loaded instructions, mode-specific references, hooks, validators, and review-gated improvements.
- TARS-managed notes use schema-validated `tars-` frontmatter properties.
- Live Obsidian Bases are available in Obsidian mode; headless users can query the same files through Claude.
- Retrieval combines SQLite FTS5 over structured memory with a local FastEmbed + sqlite-vec semantic layer over prose (journal, transcripts, contexts).
- Briefing is adaptive by default: daily, weekly, re-entry, sparse-context, and drift-aware orientation all route through `/briefing` or natural language.
- Meetings run a nuance-capture pass after summarization — contrarian views, quotes, numbers, unusual terms are preserved verbatim.
- The inbox is a first-class intake path: drop transcripts, PDFs, decks, docs, screenshots, exports, or rough notes into `inbox/pending/` and ask TARS to process the inbox in bulk.
- Integrations are provider-agnostic: skills resolve a capability (calendar, tasks, meeting-recording, data-warehouse, analytics, design, documentation, project-tracker, etc.) and the registry picks the active server.
- Extensions are workspace-installed modules for provider adapters, workflow playbooks, template packs, retrieval packs, and validators; even curated catalog extensions are copied into the user's workspace before use.
- Office output (`.pptx`, `.docx`, `.xlsx`, `.pdf`, HTML) delegates to Anthropic's first-party rendering skills; TARS owns content structuring, brand application, companion notes, and workspace filing.
- Tasks that are clearly yours are tracked without asking, and plain facts are saved, logged and reversible. Unclear tasks, decisions and judgements about people wait for your yes.
- Cold-start friction is addressed by progressive `/welcome`, seven onboarding personas, and graceful degradation when integrations are missing.
- Wikilink hygiene is centralized: every `[[…]]` flows through `format_wikilink`; smart-quote and Obsidian-illegal links are rejected at the write side; legacy broken links can be repaired in bulk.
- Startup context is time-aware instead of scan-heavy: a tiny `_system/activity-ledger.yaml` capsule tracks last use, intake gaps, overdue tasks, and active-set pressure.
- Scheduled work comes from the `schedule` setting and is registered through the `scheduler` capability ("set up my schedules"). Sweeps, briefing preparation and weekly maintenance run unattended; anything can also be run by hand.

## First run

After installing the plugin, run `/welcome`. It creates a local Markdown workspace, records your identity and persona, and then guides you into a first paste-or-upload workflow before anything is saved.

```text
/welcome
```

Then say "set up my board". A new board names one next step at a time, starting with your calendar.

## What you get over time

- **Day 1**: useful structure from pasted meetings, emails, calls, and docs.
- **Day 7**: inbox files, memory, people, decisions, and tasks start showing up in `/answer` and `/briefing`.
- **Day 30**: TARS becomes an operating layer for recurring work, follow-through, and organizational context.

## What ships in the framework

The framework ships with 16 skills, 17 slash-command wrappers, note templates, office content outlines, seven personas, live views for Obsidian mode, and deterministic maintenance scripts.

Core user-facing capabilities:
- A private day board (Day, People, Work, TARS) with one-tap handling, prepared drafts and refresh on demand
- Adaptive briefings for day-start, week planning, re-entry after time away, sparse intake, and drift
- Meeting processing that links transcripts, journal notes, decisions, and follow-through — with nuance-capture pass
- Inbox processing for bulk transcripts, PDFs, decks, docs, screenshots, exports, and raw notes
- Task extraction with accountability testing and duplicate checks; what is clearly yours is tracked without asking, anything unclear waits for your yes, and stale work surfaces only in a weekly "still relevant?" batch
- One private owner queue: questions and held facts from unattended runs are staged, not left in a run's reply; `/pending` (or "what's pending on me") lists everything open, numbered, and takes your answers in one reply, including questions left by scheduled runs from before the queue existed
- Durable memory capture for people, initiatives, decisions, products, vendors, competitors, and organizational context
- Hybrid fast lookup — FTS5 over memory, semantic over journal + transcripts + contexts, plus integrations
- Workspace navigation helpers that build bounded context from Markdown: activity gaps, entity timelines, context bundles, and archive candidate review
- Thinking that starts from what your workspace knows: strategic analysis, a pressure test that proposes changes and applies none until you accept, a room of voices you steer (including labelled simulations of people from your notes), an interactive forge that can end "killed", and parallel review lenses
- Ideation with stances, separate diverge and converge phases, and technique catalogs served a few at a time
- Requirements documents: brief, requirements document, PR/FAQ, options paper with a re-weightable matrix, and a distillate from a session log
- Focus-area planning, course correction with three options, and retrospectives; communications drafting (RASCI + brand-aware)
- Thinking sessions keep an append-only log, so an interrupted session resumes where it stopped
- `/lint --actions` materialized review queue (subsets: wikilinks, patterns, curator) + `/maintain weekly` scheduled pipeline
- `/learn patterns` for observed-preference learning (user model + workflow-alias proposals)
- `/create` office output orchestration via Anthropic's first-party skills

## Architecture at a glance

The framework uses this high-level structure:

```text
skills/           Behavioral and workflow protocols (16 skills)
commands/         Thin slash-command wrappers into the skills
hooks/            SessionStart / PreToolUse / PostToolUse / PreCompact / SessionEnd
mcp/tars-vault/   Local TARS helper + retrieval + organization tools
_system/          Source defaults for scaffolded runtime config and schemas
_views/           Source templates for optional Obsidian `.base` views
templates/        Canonical TARS note templates (+ office content outlines)
scripts/          Deterministic stdlib-only validators and maintenance utilities
.claude/skills/   Obsidian-specific helper skills used by the agent
```

A deployed TARS workspace uses this runtime layout. These directories live in your **workspace**, not in this repository. The plugin scaffolds them on first `/welcome`:

```text
_system/               Runtime config, install state, maturity, schemas, guardrails
memory/                Durable knowledge graph
journal/               Skill outputs and dated notes
contexts/              Deep reference material and generated artifacts
extensions/            Workspace-installed TARS extensions
inbox/pending/         Raw intake waiting for processing (incl. weekly review queues)
inbox/processed/       Processed intake awaiting later maintenance
tasks/                 Current task-note location
archive/               Preserved transcripts and archived material, grouped by type
templates/             User-visible templates copied for portability
scripts/               Workspace-local helper scripts
index.md               Cheat sheet and natural-language workflow guide
```

Put raw files in `inbox/pending/` and say "process inbox" or run `/maintain inbox`. TARS inventories the folder, classifies each item, routes it to the right workflow, proposes memory/tasks for review, writes durable context, and moves processed items to `inbox/processed/`.

The plugin/workspace boundary is strict: plugin-shipped skills are read-only from a user's perspective, and any auto-created or user-tunable behavior lives in the workspace (`_system/install.yaml`, `_system/extensions.yaml`, `_system/user-model.md`, `_system/workflows.yaml`, `extensions/`).

Existing workspaces do not need a manual migration. The first `/briefing` or `/lint` rebuilds the derived activity ledger; legacy `memory/tasks/` notes remain readable while new task workflows continue to use `tasks/`. Workspace extensions are installed under `extensions/` when first used, enabled matching extensions are loaded automatically before skill workflows run, and fail-closed extension ownership prevents local fallback writes for externalized capabilities.

## Quick start

1. Install the framework from the marketplace or from a local checkout.
2. Point TARS at a local folder for your Markdown workspace.
3. Run `/welcome` to scaffold the workspace, pick a persona, and set your identity.
4. Say "set up my board" and open it on your phone too.
5. Paste or upload a meeting transcript, PDF/report excerpt, email thread, or rough notes when welcome offers the first guided workflow.
6. Continue deeper setup later with `/welcome --continue-setup`; enable Obsidian with `/welcome --enable-obsidian` if you want live views.

Examples:

```text
/welcome
/briefing
/meeting
/tasks
/maintain inbox
/answer What do I know about the platform rewrite?
/think Stress-test this roadmap decision.
```

Slash commands are shortcuts. Natural-language requests work too: "process everything in my inbox", "what should I focus on today", "remember Sarah owns onboarding", or "stress-test this roadmap".

## How TARS behaves

TARS is designed to preserve signal and avoid silent drift:
- It checks the workspace before writing and classifies findings as NEW, UPDATE, REDUNDANT, or CONTRADICTS.
- It refuses workspace writes when the local helper cannot resolve a real TARS workspace or when the install record points at a different folder.
- It validates managed note frontmatter against workspace schemas before create-time writes.
- It uses the durability test before proposing memory persistence.
- It uses the accountability test before proposing tasks.
- It keeps startup context lean by rebuilding a small derived activity ledger instead of re-scanning the whole workspace on every session.
- It preserves transcript text so later queries can inspect what was actually said.
- It records framework issues and user improvement ideas in `_system/backlog/`.
- It performs scheduled or session-start maintenance to keep schemas, links, integration indexes, and archival state healthy.
- It coaches lightly through Daily Digest suggestions, milestone moments, and `/help`, with controls to show fewer tips or turn coaching off.

## Documentation map

Start here depending on what you need:
- [docs/GETTING-STARTED.md](docs/GETTING-STARTED.md) for setup and first workflows
- [docs/BOARD.md](docs/BOARD.md) for everything the day board does
- [docs/COMMANDS.md](docs/COMMANDS.md) for every command, with an example of what to say
- [docs/SETTINGS.md](docs/SETTINGS.md) for what you can change and how
- [docs/EXTENSIONS.md](docs/EXTENSIONS.md) for connecting TARS to another task system or tool
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the current system model
- [docs/KNOWLEDGE-MODEL.md](docs/KNOWLEDGE-MODEL.md) for living notes, records and which source wins
- [docs/CAPTURE.md](docs/CAPTURE.md) for autonomy tiers, the sweep, proposals, focus areas and briefings
- [docs/BUILD.md](docs/BUILD.md) for packaging and release mechanics
- [CONTRIBUTING.md](CONTRIBUTING.md) for maintenance and change hygiene
- [CHANGELOG.md](CHANGELOG.md) for release history
- [docs/CATALOG.md](docs/CATALOG.md) for the product and adoption overview
- [docs/HOSTS.md](docs/HOSTS.md) for what TARS needs from the host, by capability
- [docs/MOBILE-USAGE.md](docs/MOBILE-USAGE.md) for capturing on the go and reading prepared briefings

## License

This repository is licensed under PolyForm Noncommercial 1.0.0. See [LICENSE](LICENSE).
