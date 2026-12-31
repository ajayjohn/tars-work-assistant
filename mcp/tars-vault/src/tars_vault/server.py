"""Local helper bootstrap for tars-vault.

Wires list_tools + call_tool handlers against the tool modules under `tools/`.
Each handler is a synchronous `(**kwargs) -> dict` function; this module
translates MCP's `CallToolRequest` into keyword arguments and the returned
dict back into a TextContent payload.

The TARS_VAULT_PATH env var (or --vault) points at the local Markdown workspace
and is injected into every tool call so individual skills don't have to pass it.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path
from typing import Any

from . import __version__
from . import tools as _tools
from . import _common


def _resolve_handler(name: str):
    """Each tool module exposes a callable named identically to the module."""
    module = getattr(_tools, name)
    return getattr(module, name, module)


TOOL_REGISTRY: dict[str, Any] = {
    name: _resolve_handler(name) for name in _tools.__all__
}


# ---------------------------------------------------------------------------
# Tool schemas (JSON Schema fragments for the MCP list_tools response)
# ---------------------------------------------------------------------------

_COMMON_VAULT = {"vault": {"type": "string", "description": "Absolute workspace path (auto-injected by server if omitted)."}}


TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "update_section": {
        "description": "Replace one '## heading' section of a note in place (the write for living notes: state the current truth, no dated blocks). Stamps tars-last-confirmed and adds the source to ## Sources.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "allow_protected_paths": {"type": "boolean", "description": "Edit a file under _system/, _views/ or archive/ when the owner asked for this exact change."},
                **_COMMON_VAULT,
                "file": {"type": "string", "description": "Vault-relative note path."},
                "heading": {"type": "string"},
                "content": {"type": "string"},
                "source": {"type": "string", "description": "Wikilink or short citation for the fact."},
                "tier": {"type": "string", "enum": ["silent", "confirmed"]},
            },
            "required": ["file", "heading", "content"],
        },
    },
    "replace_text": {
        "description": "Replace an exact passage in a note (must occur once unless all=true). Living notes are stamped tars-last-confirmed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "allow_protected_paths": {"type": "boolean", "description": "Edit a file under _system/, _views/ or archive/ when the owner asked for this exact change."},
                **_COMMON_VAULT,
                "file": {"type": "string", "description": "Vault-relative note path."},
                "old": {"type": "string"},
                "new": {"type": "string"},
                "all": {"type": "boolean"},
                "source": {"type": "string"},
                "tier": {"type": "string", "enum": ["silent", "confirmed"]},
            },
            "required": ["file", "old", "new"],
        },
    },
    "rename_note": {
        "description": "Rename a subject's note in its folder, keep the old title as an alias, and rewrite links.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "file": {"type": "string", "description": "Vault-relative note path."},
                "new_title": {"type": "string"},
            },
            "required": ["file", "new_title"],
        },
    },
    "merge_notes": {
        "description": "Merge duplicate living notes into a target: copy missing sections, add aliases, rewrite links, archive sources with tars-superseded-by, refresh the hub. Confirm-tier: approved must be true.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "sources": {"type": "array", "items": {"type": "string"}},
                "target": {"type": "string"},
                "approved": {"type": "boolean"},
                "copy_missing_sections": {"type": "boolean"},
            },
            "required": ["sources", "target", "approved"],
        },
    },
    "refresh_hub": {
        "description": "Rebuild a hub note's generated block of what links to it (decisions in force, people, focus areas, subjects, recent records, artifacts).",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "file": {"type": "string", "description": "Vault-relative note path."},
            },
            "required": ["file"],
        },
    },
    "supersede_note": {
        "description": "Mark a record (usually a decision) superseded by a newer one: links both ends and repoints living notes to the new record. Confirm-tier: approved must be true.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "old": {"type": "string"},
                "new": {"type": "string"},
                "approved": {"type": "boolean"},
            },
            "required": ["old", "new", "approved"],
        },
    },
    "detect_overlap": {
        "description": "Cluster living notes that look like the same subject (shared names or aliases, similar titles, overlapping content), worst first.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "folder": {"type": "string"},
                "threshold": {"type": "number"},
                "limit": {"type": "integer"},
            },
        },
    },
    "plan_note_migration": {
        "description": "Read-only plan for folding an append-log living note into its type's fixed sections: template sections, mapped sections, dated blocks newest first, keys outside the schema.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "file": {"type": "string", "description": "Vault-relative note path."},
            },
            "required": ["file"],
        },
    },
    "migrate_keys": {
        "description": "Bring typed notes' frontmatter onto their schema in bulk: plan by default; apply renames synonyms, folds name/related keys, and applies keep/drop/rename decisions for the rest (snapshot first, approved=true).",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "apply": {"type": "boolean"},
                "approved": {"type": "boolean"},
                "decisions": {"type": "object", "description": "{'type.key' or 'key': 'keep' | 'drop' | 'rename:<schema key>'}"},
                "accept_recommended": {"type": "boolean"},
            },
        },
    },
    "session_digest": {
        "description": "Sessions source for the sweep: list unread session markers (scheduled runs come back with the open questions their final message left unstaged), read one session's conversation text (paged), or record it as digested in the day's session-digest record. Each session is read once. unstaged (days, default 30) is the owner-queue backfill: scheduled runs not yet checked, read or not, with their candidates; checked(session_ids) marks them done.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["list", "read", "record", "unstaged", "checked"]},
                "session_id": {"type": "string"},
                "session_ids": {"type": "array", "items": {"type": "string"}},
                "days": {"type": "integer", "description": "unstaged: how far back to look (default 30)."},
                "offset": {"type": "integer"},
                "max_chars": {"type": "integer"},
                "outcome": {"type": "string", "enum": ["digested", "nothing-durable", "skipped"]},
                "summary": {"type": "string"},
                "applied": {"type": "array", "items": {"type": "string"}},
                "proposals": {"type": "array", "items": {"type": "string"}},
                "held": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    "sweep_state": {
        "description": "Sweep plumbing: start a run (watermarks, caps, read budget, message scopes; refuses while another run is active unless acknowledge_active=true), triage messages or intake items (with source: already-recorded ids come back as seen; no_watermark when a source has none), record decided items, spend one body read from the hard budget (call before every read; obey allowed=false; purpose, override with reason), finish a run (watermarks checked against recorded items, health as a string or {status, ahead, note}, advance_exhausted, stale_run), or status (unfinished runs, reads by run/source/purpose, left_today, raised settings).",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["start", "triage", "record", "spend", "finish", "status"]},
                "mode": {"type": "string", "enum": ["attended", "unattended"]},
                "run_id": {"type": "string"},
                "kind": {"type": "string", "enum": ["message", "chat", "intake"]},
                "items": {"type": "array", "items": {"type": "object"}},
                "recent_correspondents": {"type": "array", "items": {"type": "string"}},
                "owner_addresses": {"type": "array", "items": {"type": "string"}},
                "source": {"type": "string"},
                "conversation_id": {"type": "string"},
                "watermarks": {"type": "object"},
                "health": {"type": "object"},
                "counts": {"type": "object"},
                "status": {"type": "string", "enum": ["complete", "partial", "blocked"]},
                "exhausted": {"type": "array", "items": {"type": "string"},
                              "description": "finish: sources whose listing from the old watermark returned nothing more."},
                "ahead": {"type": "object", "description": "finish: {source: n} items known but not listed this run."},
                "folders": {"type": "object", "description": "finish: {source: {total, ids?}} for hand-filled folder sources."},
                "advance_exhausted": {"type": "boolean",
                                      "description": "finish: move each exhausted source's watermark to its newest recorded item."},
                "sources": {"type": "array", "items": {"type": "string"}, "description": "start: the sources this run will sweep."},
                "light": {"type": "boolean", "description": "start: a light run, at most sweep.light_reads bodies (automatic inside a light board run)."},
                "acknowledge_active": {"type": "boolean", "description": "start: run even though another run is active."},
                "purpose": {"type": "string", "description": "spend: what the read is for (sweep, answer, briefing, ...)."},
                "override": {"type": "boolean", "description": "spend: go past the budget, up to the override cap; needs reason."},
                "reason": {"type": "string"},
                "allow": {"type": "array", "items": {"type": "string"},
                          "description": "triage kind=chat: chat ids to keep; others come back as not_allowed."},
            },
        },
    },
    "proposals": {
        "description": "The owner's private queue: tasks TARS tracks, task proposals, discussion points, questions and confirmations (held facts). stage (capped, de-duplicated; a repeated question bumps seen_count; a task that is clearly the owner's is tracked without asking when tasks.tracking is auto), list, pending (all open items grouped and numbered, oldest first, with a Markdown rendering), resolve (promote needs approved=true after the user's reply; answer records answer text and returns the owning skill's route; track, done, handled, dismiss with a reason, skip, discussed, defer, reopen; ids or numbers from the last pending listing), age (re-ask once after queue.stale_days, then close as no answer; only silent-tier defaults apply), reconcile (against provider items the agent read: finished ones close here too, vanished ids are marked orphaned, never deleted), duplicates (pairs among open entries, run after reconcile), asks (how often each kind of context question was asked, answered and ignored; change or reset one) or insights (today's \"worth knowing\" notes; add or dismiss). Never sent to the tasks provider except promoted tasks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["stage", "list", "pending", "resolve", "age", "reconcile",
                                                      "duplicates", "asks", "insights"]},
                "provider_items": {"type": "array", "items": {"type": "object"},
                                   "description": ("reconcile: [{id, title?, status?, done?}] as read from the tasks provider; "
                                                   "done: true closes the entry here too.")},
                "lookups": {"type": "object", "description": "reconcile: {provider id: true if it exists, false if gone, \"done\" if finished}."},
                "provider_items_complete": {"type": "boolean",
                                            "description": "reconcile: provider_items is the full listing, so a missing id is gone."},
                "items": {"type": "array", "items": {"type": "object"},
                          "description": ("stage: [{kind, title, ...}]. task/discussion: person?, due?, source, source_link?, "
                                          "evidence? (the exact words), external_id?, window? (when there is no date). task also: "
                                          "yours (true only when clearly the owner's own), involves (list of money, people, "
                                          "outsiders; [] when none), asked_again?, distinct? (true when it is a "
                                          "different ask from a similar closed one), owed_by (them when the person owes it "
                                          "to the owner), area (its focus area). question/confirm: context (what prompted it), source, "
                                          "source_link?, target?, on_answer (what TARS does with the answer), options?, "
                                          "recommended?, default_tier? (silent|confirm), skill? (owning skill), person?. "
                                          "question about something TARS cannot see: gap, assume (what TARS does without an "
                                          "answer), subject?, expires? (ISO date). confirm: old?, new?, old_at?, new_at?, "
                                          "old_source?, new_source?. insights: [{title, evidence: [{text, source, at?, link?}] "
                                          "(two or more), next, subject?}].")},
                "gap": {"type": "string", "enum": ["meeting_no_notes", "overdue_no_evidence", "unexplained_change",
                                                   "gone_quiet", "sources_disagree", "area_at_risk"],
                        "description": "asks: the kind to change."},
                "ask": {"type": "string", "enum": ["less", "normal", "off", "reset"],
                        "description": "asks: how often to ask this kind, only when the owner said so; reset forgets the counts."},
                "dismiss": {"type": "array", "items": {"type": "string"}, "description": "insights: ids to take off today's notes."},
                "run_id": {"type": "string",
                           "description": "stage: the sweep run id for tasks; any run label for questions and confirmations."},
                "source_item": {"type": "string"},
                "status": {"type": "string", "enum": ["open", "tracked", "active", "done", "handled", "promoted",
                                                      "dismissed", "discussed", "orphaned", "answered", "no-answer", "defaulted", "assumed", "all"]},
                "kind": {"type": "string", "enum": ["task", "discussion", "question", "confirm"]},
                "person": {"type": "string"},
                "query": {"type": "string", "description": "list: keep entries whose title, context, target or person contain every word."},
                "ids": {"type": "array", "items": {"type": "string"}},
                "numbers": {"type": "array", "items": {"type": "integer"},
                            "description": "resolve: item numbers from the last pending listing, instead of ids."},
                "decision": {"type": "string", "enum": ["promote", "track", "done", "handled", "dismiss", "skip", "discussed",
                                                        "defer", "answer", "reopen"]},
                "reason": {"type": "string", "enum": ["not-mine", "not-worth-it", "duplicate", "wrong", "too-late", "other"],
                           "description": "resolve decision=dismiss: why, so TARS can learn from it."},
                "note": {"type": "string", "description": "resolve: the owner's own words about closing it."},
                "answer": {"type": "string", "description": "resolve decision=answer: the owner's answer for every id given."},
                "answers": {"type": "object",
                            "description": "resolve decision=answer: {id or number: the owner's answer text}."},
                "limit": {"type": "integer", "description": "pending: return only the first N numbered items (counts stay complete)."},
                "approved": {"type": "boolean"},
            },
        },
    },
    "board": {
        "description": "The owner's day board (a private page). status (connected page, whether a newer page ships, open routes), connect, begin (open a run: its mode, steps and everything it needs from the workspace, or started false when it must stop), decide (compare source listings with the last finished run: the ids that are new, or nothing_new), prepare (save the headline, meetings, briefs, drafts and suggestions a run wrote; what the owner closed stays closed and comes back in skipped), build (compose the page's documents from the owner queue, task notes, focus areas and what was prepared; returns only changed files, each with ifVersion), published (record the versions written), apply (the owner's taps, each once; returns routes for skills), settle (routes finished, with the reply to show, or failed with a note), result (keep what a workflow made, so the owner finds it again), refresh (progress shown on the page) and briefing (the prepared day as the text of the daily briefing note, with the day it is for). Makes no network calls: the board skill moves the files.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["status", "connect", "disconnect", "begin", "decide", "prepare", "build", "published",
                                                      "apply", "settle", "result", "refresh", "briefing"]},
                "slug": {"type": "string"},
                "url": {"type": "string"},
                "trigger": {"type": ["object", "null"],
                            "description": "connect: {server, tool, args: [input per job]} the page may call to start a refresh; null clears it."},
                "page_published": {"type": "boolean", "description": "connect: the shipped page file was just published there."},
                "day": {"type": "object", "description": ("prepare: {date, title, sub, sources: [{name, state: ok|partial|missing, note}], "
                                                          "events: [{start HH:MM, end, title, item, clash}], moved: [{title, line, item}], "
                                                          "ahead: [{date, title, line, item}]}. item is an item key, queue id or note path.")},
                "items": {"type": "array", "items": {"type": "object"},
                          "description": ("prepare: [{key, ref? (queue id or note path it enriches), kind: clash|reply|decision|document|"
                                          "meeting|personal|task|person, title, sub, why, who, body: [paragraph], facts: [[label, text]], "
                                          "options: [{label, note, suggested}], draft, draft_kind: email|document, links: [{label, url}], "
                                          "people, time, due, area, section: first|later|ahead|meeting, until, asked_again (true only "
                                          "when someone newly asked for something the owner closed), evidence (what the text rests on: message ids and dates; unchanged evidence keeps the text), change (one line on what is new; needs evidence), blocks (what a wait holds up), next_check (date), run_link; "
                                          "meetings also: event, purpose, last_agreed, talk: [text], moved_from}].")},
                "mode": {"type": "string", "enum": ["morning", "light", "taps", "check", "rebuild"],
                         "description": "begin: leave out to let the helper choose (first run of the day: morning, later: light)."},
                "auto": {"type": "boolean", "description": "begin: true when a schedule or the page started this run, not the owner. Counts against board.auto_runs_per_day."},
                "again": {"type": "boolean", "description": "begin: the owner asked to start over while a run still looks open."},
                "sources": {"type": "array", "items": {"type": "string"}, "description": "begin: the source names this run will list."},
                "listings": {"type": "object", "description": "decide: {source: {items: [{id, at?, state?}], complete: true only when nothing was cut off, whole: true when the listing holds every entry (a calendar)}}. Never message text."},
                "carried": {"type": "object", "description": "refresh done or partial: {source: [ids]} listed but not dealt with; they stay new for the next run."},
                "away": {"type": "array", "items": {"type": "object"}, "description": "prepare: [{start, end}] days the owner is away; automatic runs stop on them."},
                "remove": {"type": "array", "items": {"type": "string"},
                           "description": "prepare: keys, refs or item ids of prepared items to take back."},
                "people": {"type": "array", "items": {"type": "object"}, "description": "prepare: [{name, line, raise: [text], next (date of the next meeting with them)}]."},
                "work": {"type": "object", "description": ("prepare: {suggested: [{key, name, why, line, items}], "
                                                           "left_out: [{title, why}], sees: {focus-area path or id: [line]}, plan: {path or id: {next, blockers, decisions: [{text, date?, from: you|tasks|tars}]}}, "
                                                           "areas: [{id, name, owner, delegated, summary, due}] only when another system holds them}.")},
                "log": {"type": "array", "items": {"type": "object"}, "description": "prepare: [{source, line}] what this run did."},
                "versions": {"type": "object", "description": "published: {document path: version returned by the write}."},
                "only_versions": {"type": "boolean",
                                  "description": "published: correct the versions after a conflict without marking anything written."},
                "taps": {"type": "array", "items": {"type": "object"}, "description": "apply: the tap documents read from the page."},
                "ids": {"type": "array", "items": {"type": "string"}, "description": "settle: route ids the skill finished."},
                "replies": {"type": "object",
                            "description": "settle: {route id: {text, links: [{label, url}], run_link?}} the answer the owner sees on the item; it also settles the route."},
                "kind": {"type": "string", "enum": ["meeting", "briefing", "create", "initiative", "maintain", "answer"], "description": "result: what made it."},
                "title": {"type": "string", "description": "result: what it is, in one line."},
                "line": {"type": "string", "description": "result: what came of it, in a few sentences."},
                "person": {"type": "string"}, "area": {"type": "string"}, "item": {"type": "string"},
                "run_link": {"type": "string", "description": "result: the https://claude.ai address of the chat that made it, when known."},
                "opened": {"type": "array", "items": {"type": "string"}, "description": "begin: prefs/opened from the page, as read (hours the owner opened it)."},
                "sources_failed": {"type": "object", "description": "refresh: {source: why it could not be read}."},
                "failed": {"type": "object",
                           "description": "settle: {route id: one plain sentence on what went wrong}; the route stays open and the owner sees it."},
                "state": {"type": "string", "enum": ["start", "step", "done", "partial", "failed"]},
                "step": {"type": "integer", "minimum": 1, "maximum": 5},
                "request": {"type": ["object", "string"], "description": "begin: the page's refresh/request document as read; the helper takes its mode and drops an old one. refresh start: its id."},
                "note": {"type": "string", "description": "refresh: one plain sentence for the owner, e.g. which source failed."},
            },
        },
    },
    "freshness": {
        "description": "Compute freshness bands from last activity (settings thresholds). Daily returns fresh and aging items ranked by a weight that fades with age; weekly also returns the stale and expired 'still relevant?' batch. Never closes anything.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "items": {"type": "array", "items": {"type": "object"}},
                "paths": {"type": "array", "items": {"type": "string"}},
                "scope": {"type": "string", "enum": ["focus-areas", "tasks", "workspace"]},
                "mode": {"type": "string", "enum": ["daily", "weekly"]},
                "today": {"type": "string"},
            },
        },
    },
    "understanding_check": {
        "description": "Weekly understanding check: up to five beliefs from living notes, those contradicted by newer records first, then the oldest confirmed.",
        "inputSchema": {"type": "object", "properties": {**_COMMON_VAULT, "limit": {"type": "integer"}}},
    },
    "write_profile": {
        "description": "Save the reviewed user model or working agreement produced by learn calibrate (_system/user-model.md or _system/working-agreement.md). Needs approved=true.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "kind": {"type": "string", "enum": ["user-model", "working-agreement"]},
                "content": {"type": "string"},
                "approved": {"type": "boolean"},
            },
            "required": ["kind", "content"],
        },
    },
    "scheduled_jobs": {
        "description": "Scheduled runs from the single 'schedule' setting: plan returns each job's cron, name and generated prompt (with the extension pre-flight), what to register, update or remove, which jobs overlap, and a suggested schedule for the owner to accept or refuse; record stores a registration after the scheduler call succeeded.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["plan", "record"]},
                "scheduler_timezone": {"type": "string", "description": "IANA zone the scheduler runs crons in (default: this computer's zone)."},
                "job": {"type": "string"},
                "scheduler": {"type": "string"},
                "id": {"type": "string"},
                "remove": {"type": "boolean"},
            },
        },
    },
    "setup_status": {
        "description": "How far setup is, worked out from evidence (settings, extensions, last test or read, notes, board, schedule): each step done, skipped or open with the phrase to say, each connection's state, and the one next step. skip, dismiss and reset keep the owner's choice; tested records how one small read through a ready-made connection went (time and outcome, no content).",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["status", "skip", "dismiss", "reset", "tested"]},
                "step": {"type": "string", "description": "tools, people, areas, unseen, board, schedule, or tools.<capability> for one tool the owner does not use."},
                "capability": {"type": "string", "description": "For tested: calendar, email, messages, tasks, meeting-recording, documents, ..."},
                "result": {"type": "string", "enum": ["passed", "failed"]},
            },
        },
    },
    "snapshot_notes": {
        "description": "Copy notes (default memory/) into _system/backups/snapshots/ before consolidation or migration.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "paths": {"type": "array", "items": {"type": "string"}},
                "label": {"type": "string"},
            },
        },
    },
    "read_note": {
        "description": "Read a vault note and return parsed frontmatter + body.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "file": {"type": "string", "description": "Vault-relative path (with or without .md)."},
            },
            "required": ["file"],
        },
    },
    "read_system_file": {
        "description": "Read a managed system file and parse YAML files into structured data.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "file": {"type": "string", "description": "Path under _system/."},
                "path": {"type": "string", "description": "Compatibility alias for file."},
            },
        },
    },
    "create_note": {
        "description": "Create a new vault note with frontmatter. Fails if path exists unless overwrite=true.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "name": {"type": "string"},
                "path": {"type": "string"},
                "template": {"type": "string"},
                "frontmatter": {"type": "object"},
                "body": {"type": "string"},
                "overwrite": {"type": "boolean"},
                "allow_user_properties": {"type": "boolean"},
                "allow_protected_paths": {"type": "boolean"},
                "auto_alias": {"type": "boolean"},
                "validate": {"type": "boolean"},
            },
            "required": ["path"],
        },
    },
    "append_note": {
        "description": "Append content to an existing note, auto-chunked at 40KB.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "file": {"type": "string"},
                "content": {"type": "string"},
                "chunk_size": {"type": "integer"},
            },
            "required": ["file", "content"],
        },
    },
    "write_note_from_content": {
        "description": "Create a note without a pre-registered template (alias of create_note).",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "path": {"type": "string"},
                "frontmatter": {"type": "object"},
                "body": {"type": "string"},
                "content": {"type": "string"},
                "overwrite": {"type": "boolean"},
                "allow_user_properties": {"type": "boolean"},
                "allow_protected_paths": {"type": "boolean"},
                "auto_alias": {"type": "boolean"},
                "validate": {"type": "boolean"},
            },
            "required": ["path"],
        },
    },
    "update_frontmatter": {
        "description": "Update one or more frontmatter properties on a note. Set value to null to remove.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "file": {"type": "string"},
                "updates": {"type": "object"},
                "property": {"type": "string"},
                "value": {},
                "allow_user_properties": {"type": "boolean"},
                "allow_protected_paths": {"type": "boolean"},
            },
            "required": ["file"],
        },
    },
    "search_by_tag": {
        "description": "Find notes whose frontmatter `tags:` contains a given tag, with optional text and frontmatter filters.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "tag": {"type": "string"},
                "query": {"type": "string"},
                "frontmatter": {"type": "object"},
                "limit": {"type": "integer"},
                "prefix_match": {"type": "boolean"},
            },
            "required": ["tag"],
        },
    },
    "archive_note": {
        "description": "Archive a note (tag + move to a typed archive/<kind>/YYYY-MM/ path) with guardrails.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "file": {"type": "string"},
                "reason": {"type": "string"},
                "force": {"type": "boolean"},
                "dry_run": {"type": "boolean"},
                "allow_protected_paths": {"type": "boolean"},
            },
            "required": ["file"],
        },
    },
    "move_note": {
        "description": "Move a note and rewrite path-qualified wikilinks that referenced it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "src": {"type": "string"},
                "dst": {"type": "string"},
                "rewrite_wikilinks": {"type": "boolean"},
                "allow_protected_paths": {"type": "boolean"},
            },
            "required": ["src", "dst"],
        },
    },
    "classify_file": {
        "description": "Propose a taxonomy target path for a loose file.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "path": {"type": "string"},
            },
            "required": ["path"],
        },
    },
    "detect_near_duplicates": {
        "description": "Identify likely-duplicate notes within a folder.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "folder": {"type": "string"},
                "min_cluster": {"type": "integer"},
            },
        },
    },
    "resolve_capability": {
        "description": (
            "Resolve a capability (e.g. 'calendar') to the tools that provide it. "
            "Checks enabled extensions' provides, then integrations.md preferences, then the "
            "tools registry. Returns resolution: resolved | unresolved | ambiguous."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "capability": {"type": "string"},
                "session_tools": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional tool names visible in this session; matched on the tool suffix.",
                },
            },
            "required": ["capability"],
        },
    },
    "methods": {
        "description": "Critique and ideation method catalogs: categories, a filtered list (at most 15; the full catalog is never listed), one method, or a category-diverse random draw.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["categories", "list", "get", "draw"]},
                "catalog": {"type": "string", "enum": ["critique", "ideation"]},
                "category": {"type": "string"},
                "categories": {"type": "array", "items": {"type": "string"}},
                "tag": {"type": "string"},
                "query": {"type": "string"},
                "name": {"type": "string"},
                "n": {"type": "integer"},
                "exclude": {"type": "array", "items": {"type": "string"}},
                "seed": {"type": "integer"},
            },
            "required": ["action"],
        },
    },
    "session_log": {
        "description": "Append-only thinking-session log: start, append entries (idea, decision, assumption, crack, direction, technique, question, finding, note), read, list open logs to resume, close with an outcome.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["start", "append", "read", "list", "close"]},
                "topic": {"type": "string"},
                "skill": {"type": "string"},
                "kind": {"type": "string"},
                "log": {"type": "string"},
                "entries": {"type": "array", "items": {"type": "object"}},
                "type": {"type": "string"},
                "text": {"type": "string"},
                "status": {"type": "string", "enum": ["open", "closed", "all"]},
                "query": {"type": "string"},
                "limit": {"type": "integer"},
                "outcome": {"type": "string", "enum": ["hardened", "killed", "clearer", "complete", "abandoned"]},
                "summary": {"type": "string"},
            },
            "required": ["action"],
        },
    },
    "read_setting": {
        "description": "Read installation settings (_system/settings.yaml with extension and schema defaults). Pass a dotted key or prefix, or omit for all.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "key": {"type": "string"},
            },
        },
    },
    "write_setting": {
        "description": "Set one installation setting in _system/settings.yaml (validated against its type; comments and other keys kept; backed up and logged). Only when the owner asked.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "key": {"type": "string", "description": "Dotted key from docs/SETTINGS.md, or extensions.<id>.<key>."},
                "value": {"description": "New value; type must match the setting."},
                "set_by": {"type": "string", "description": "Run or session id making the change (listed while a number stays above its default)."},
            },
            "required": ["key", "value"],
        },
    },
    "away_plan": {
        "description": "Per-day planning facts from the owner's away periods (from the availability capability): capacity, zone changes, items due while away, last work day before and first after. Read-only; never reschedules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "periods": {"type": "array", "items": {"type": "object"}, "description": "[{kind, start, end, zone?, destination?, confidence?}] with ISO dates, inclusive."},
                "start": {"type": "string", "description": "ISO date; default today."},
                "end": {"type": "string", "description": "ISO date; default start + 6 days."},
                "items": {"type": "array", "items": {"type": "object"}, "description": "[{id, title?, due}] to check against the away periods."},
            },
            "required": ["periods"],
        },
    },
    "uninstall_extension": {
        "description": "Uninstall a workspace extension: remove its registry entry, move its folder to archive/extensions/, drop its fail-closed guards. Requires approved=true after the owner agreed.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "id": {"type": "string"},
                "approved": {"type": "boolean"},
            },
            "required": ["id", "approved"],
        },
    },
    "list_extensions": {
        "description": "List workspace-installed TARS extensions and validation status.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
            },
        },
    },
    "validate_extension": {
        "description": "Validate a workspace extension. test_result records how its small test read went (time and outcome, no content); enable turns it on and needs a passed test and the owner's yes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "extension_id": {"type": "string"},
                "id": {"type": "string", "description": "Compatibility alias for extension_id."},
                "path": {"type": "string", "description": "Workspace-relative path under extensions/."},
                "test_result": {"type": "string", "enum": ["passed", "failed"]},
                "enable": {"type": "boolean"},
            },
        },
    },
    "resolve_extension": {
        "description": "Resolve enabled workspace extensions for a core skill/mode/capability/provider.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "skill": {"type": "string"},
                "mode": {"type": "string"},
                "capability": {"type": "string"},
                "provider": {"type": "string"},
                "tool_names": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    "read_extension": {
        "description": "Read an approved entrypoint file from a registered workspace extension.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "extension_id": {"type": "string"},
                "id": {"type": "string", "description": "Compatibility alias for extension_id."},
                "file": {"type": "string", "description": "Extension-relative file. Defaults to instructions entrypoint."},
                "offset": {"type": "integer", "description": "Character offset to start reading from (paging)."},
                "max_chars": {"type": "integer"},
            },
        },
    },
    "scaffold_extension": {
        "description": "Create a disabled workspace extension and registry entry. With capability and tools it writes a read-only connection with an instruction outline to complete.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "extension_id": {"type": "string"},
                "id": {"type": "string", "description": "Compatibility alias for extension_id."},
                "name": {"type": "string"},
                "type": {"type": "string"},
                "capability": {"type": "string"},
                "skills": {"type": "array", "items": {"type": "string"}},
                "modes": {"type": "array", "items": {"type": "string"}},
                "tools": {"type": "array", "items": {"type": "string"},
                          "description": "Tool names or patterns that serve the capability."},
                "scope": {"type": "array", "items": {"type": "string"},
                          "description": "Conversations TARS may read; required for messages."},
                "enable": {"type": "boolean"},
                "overwrite": {"type": "boolean"},
            },
        },
    },
    "install_extension": {
        "description": "Copy an extension source directory into workspace extensions/ and register it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "source_path": {"type": "string"},
                "source": {"type": "string", "description": "Install provenance label such as local or catalog."},
                "enable": {"type": "boolean"},
            },
            "required": ["source_path"],
        },
    },
    "resolve_alias": {
        "description": "Resolve an alias, abbreviation, or short name to a canonical TARS record.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "name": {"type": "string"},
                "alias": {"type": "string"},
                "kind": {"type": "string"},
                "kind_hint": {"type": "string"},
                "context": {"type": "string"},
            },
        },
    },
    "runtime_info": {
        "description": (
            "Check whether the local TARS helper is connected and report required/optional runtime health. "
            "register_install=true writes the user-level install pointer for this workspace (upgrade path)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "register_install": {"type": "boolean", "description": "Write the install pointer for this workspace if it is missing or names another folder."},
                "repair": {"type": "boolean", "description": "Apply every safe repair: restore a missing schema, upgrade it to the installed plugin's, register the install pointer, sweep stray backups, re-index notes edited outside TARS, then record the installed plugin version. Never rewrites user notes; key migration is a separate, approved migrate_keys call."},
            },
        },
    },
    "refresh_integrations": {
        "description": (
            "Rebuild _system/tools-registry.yaml from the tools visible in this session "
            "(session_tools) and any workspace .mcp.json."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "dry_run": {"type": "boolean"},
                "session_tools": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Full tool names the agent can see, e.g. mcp__<server>__<tool>.",
                },
            },
        },
    },
    "scan_secrets": {
        "description": "Classify content against _system/guardrails.yaml patterns, or scan a workspace file or folder (path, \".\" for the whole workspace) and return file and line of each hit, never the matched text.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "content": {"type": "string"},
                "path": {"type": "string", "description": "Workspace-relative file or folder; \".\" scans the whole workspace."},
                "class": {"type": "string", "enum": ["all", "credential", "flagged_content"],
                          "description": "With path: credential (stored secrets and identifiers) or flagged_content (sensitive topics)."},
            },
        },
    },
    "lint_scan": {
        "description": "Run lint's scanners inside the helper, so lint needs no shell access to the plugin folder: knowledge, schema, secrets, health, wikilinks, heal, hydration, or all. apply=true only for wikilinks, heal or hydration (the repair tier).",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "check": {"type": "string", "enum": ["all", "knowledge", "schema", "secrets", "health", "wikilinks", "heal", "hydration"]},
                "apply": {"type": "boolean"},
                "timeout_s": {"type": "number"},
            },
        },
    },
    "telemetry_rollup": {
        "description": "Roll up the workspace's telemetry inside the helper (no shell needed): skill and tool use, errors and trends over the last days, and tokens and duration of each scheduled run whose transcript is on this computer.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "days": {"type": "integer"},
                "since": {"type": "string"},
                "until": {"type": "string"},
                "format": {"type": "string", "enum": ["json", "text"]},
            },
        },
    },
    "extract_text": {
        "description": "Plain text from a large saved tool result (HTML, JSON or text) in pages, inside the helper, for runs with no shell. path: absolute path inside the workspace, a temporary folder or a tool-results folder.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "path": {"type": "string"},
                "max_chars": {"type": "integer"},
                "offset": {"type": "integer"},
            },
            "required": ["path"],
        },
    },
    "housekeeping_state": {
        "description": "Read (status) or record lint's and maintain's run state in _system/housekeeping-state.yaml: one section at a time (last_health_check, last_maintenance, last_sync, inbox, archive, last_run, tasknotes_title_backfill_done); dates default to today.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "action": {"type": "string", "enum": ["status", "record"]},
                "section": {"type": "string"},
                "values": {"description": "The section's fields (a boolean for tasknotes_title_backfill_done)."},
            },
        },
    },
    "scaffold_workspace": {
        "description": "Create the deterministic first-run TARS workspace directory tree and starter files.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "workspace_type": {"type": "string", "enum": ["headless", "obsidian"]},
                "user_name": {"type": "string"},
                "user_role": {"type": "string"},
                "company": {"type": "string"},
                "persona": {"type": "string"},
                "overwrite": {"type": "boolean"},
                "allow_claude_home": {"type": "boolean"},
                "timezone": {"type": "string", "description": "IANA time zone; defaults to the system time zone."},
                "register_install": {
                    "type": "boolean",
                    "description": "Record this workspace in the user-level install pointer so hooks and the helper find it from any folder. /welcome sets this to true.",
                },
            },
        },
    },
    "workspace_map": {
        "description": "Return a compact active-workspace map: active file counts, initiatives, tasks, inbox, and recent journal.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "limit": {"type": "integer", "description": "Maximum rows per repeated section."},
            },
        },
    },
    "context_gaps": {
        "description": "Detect time-aware context gaps: disuse, overdue tasks, sparse transcripts, and inbox backlog. typed_gaps lists what TARS cannot see and could ask about, each with evidence, what an answer changes and what is assumed without one; an entry with may_ask true can be passed as it is to proposals(action=stage).",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "days_without_transcript": {"type": "integer"},
                "stale_days": {"type": "integer"},
                "seen": {"type": "object",
                         "description": ("What this run already read, never message text: {meetings: [{id, title, start, end, people}], "
                                         "tasks: [{id, title, due, done}], changes: [{subject, title, field, old, new, at, source, "
                                         "link?, person?, reason?}], conflicts: [{subject, title, person?, claims: [{text, source, at, link?}]}], "
                                         "activity: {subject: last ISO time}}.")},
            },
        },
    },
    "entity_timeline": {
        "description": "History for one entity or topic: dated records (journal, decisions, meetings, transcripts) newest first, each flagged with nature and superseded. Living notes hold current truth; use this for what changed and when.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "records_only": {"type": "boolean", "description": "Default true: list records only (history); living notes hold current truth."},
                **_COMMON_VAULT,
                "query": {"type": "string"},
                "kind": {"type": "string", "description": "Optional tag kind filter, e.g. person, initiative, decision."},
                "limit": {"type": "integer"},
            },
            "required": ["query"],
        },
    },
    "context_bundle": {
        "description": "Build a bounded context pack for a question or workflow from workspace map + entity timeline.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "query": {"type": "string"},
                "limit": {"type": "integer"},
            },
            "required": ["query"],
        },
    },
    "archive_candidates": {
        "description": "Run the lifecycle archive candidate dry-run and include active-set pressure. Never deletes or archives.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "check": {"type": "string", "enum": ["all", "memory", "workflows", "inbox"]},
                "active_limit": {"type": "integer"},
            },
        },
    },
    "fts_search": {
        "description": "SQLite FTS5 keyword search over the vault search index.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "query": {"type": "string"},
                "scope": {"type": "string"},
                "tier": {"type": "string"},
                "source_types": {"type": "array", "items": {"type": "string"}},
                "limit": {"type": "integer"},
            },
            "required": ["query"],
        },
    },
    "semantic_search": {
        "description": "Hybrid semantic + FTS search over journal/transcripts/contexts prose.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "query": {"type": "string"},
                "scope": {"type": "string"},
                "limit": {"type": "integer"},
                "top_k": {"type": "integer"},
                "since": {"type": "string"},
                "until": {"type": "string"},
                "date_range": {"type": "object"},
                "semantic_weight": {"type": "number"},
            },
            "required": ["query"],
        },
    },
    "rerank": {
        "description": "Deterministic rerank with recency + source boosts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "results": {"type": "array"},
                "query": {"type": "string"},
                "recency_boost": {"type": "number"},
            },
            "required": ["results"],
        },
    },
    "format_wikilink": {
        "description": (
            "Resolve raw text into an Obsidian-safe wikilink via the alias "
            "registry and vault file lookup. Returns status=resolved | "
            "disambiguation_needed | new_entity | error. Skills MUST use this "
            "instead of hand-forming [[...]] from user-provided text."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                **_COMMON_VAULT,
                "text": {
                    "type": "string",
                    "description": "Reference text to convert into a wikilink.",
                },
                "kind": {
                    "type": "string",
                    "description": (
                        "Optional entity kind hint (person, vendor, competitor, "
                        "product, initiative, decision, org-context). Restricts "
                        "alias-registry matches when provided."
                    ),
                },
            },
            "required": ["text"],
        },
    },
}


WRITE_TOOLS = {
    "uninstall_extension",
    "write_setting",
    "append_note",
    "archive_note",
    "create_note",
    "install_extension",
    "move_note",
    "refresh_integrations",
    "scaffold_extension",
    "scaffold_workspace",
    "update_frontmatter",
    "validate_extension",
    "write_note_from_content",
}

READ_TOOLS = set(TOOL_REGISTRY) - WRITE_TOOLS


def _validate_kwargs(tool_name: str, schema: dict[str, Any], kwargs: dict[str, Any]) -> str | None:
    declared = set(schema.get("properties", {}).keys())
    extras = sorted(k for k in kwargs if k not in declared)
    if extras:
        label = "argument" if len(extras) == 1 else "arguments"
        return f"unknown {label} for {tool_name}: {', '.join(extras)}"
    return None


def _resolve_call_vault(args: dict[str, Any], default_vault: str | None) -> tuple[Path | None, str | None]:
    if args.get("vault"):
        vault = _common.resolve_vault_path(args["vault"])
        _remember_workspace(vault)
        return vault, None
    vault, err = _common.resolve_vault_strict(env_value=default_vault or None)
    if err:
        return None, err
    return vault, None


def _remember_workspace(vault: Path) -> None:
    """Record the install pointer when a call names a workspace and none exists.

    Hosts that pass ``${TARS_VAULT_PATH}`` unexpanded leave the helper with only
    the pointer to find the workspace. ``register_pointer`` writes it only for a
    folder whose own install record names it, and never replaces a pointer that
    names another live workspace.
    """
    if not (vault / "_system" / "install.yaml").is_file():
        return
    try:
        from . import repair

        repair.register_pointer(vault)
    except Exception:
        pass


def _enforce_install_alignment(tool_name: str, vault: Path) -> dict[str, Any] | None:
    if os.environ.get("TARS_VAULT_WRITE_ANYWAY") == "1":
        return None
    aligned, warning = _common.verify_install_alignment(vault)
    if aligned:
        return None
    if tool_name in WRITE_TOOLS:
        return _common.error(warning or "workspace install record does not match this folder")
    try:
        from .telemetry import append_event

        append_event(
            vault,
            {
                "event": "vault_alignment_warning",
                "tool": tool_name,
                "warning": warning,
            },
        )
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# MCP server transport
# ---------------------------------------------------------------------------


def _resolve_default_vault(vault_path: str | None) -> str:
    """Return the vault path that tool calls default to (env > --vault > error)."""
    return vault_path or os.environ.get("TARS_VAULT_PATH") or ""


def _check_install_record(vault_path: str) -> None:
    """Emit a stderr warning if _system/install.yaml disagrees with vault_path.

    Hooks already enforce the deny path; this is a server-side observability
    breadcrumb so operators see the same warning regardless of transport.
    """
    if not vault_path:
        return
    try:
        from pathlib import Path
        import re

        vault = Path(vault_path).expanduser().resolve()
        install_path = vault / "_system" / "install.yaml"
        if not install_path.is_file():
            return
        text = install_path.read_text(encoding="utf-8")
        stored = ""
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^(workspace_path|vault_path)\s*:\s*(.*?)\s*$", line)
            if m:
                stored = m.group(2).strip().strip('"').strip("'")
                if m.group(1) == "workspace_path":
                    break
        if stored and Path(stored).expanduser().resolve() != vault:
            print(
                f"tars-vault: install.yaml workspace_path={stored} disagrees with "
                f"server workspace={vault}. Hooks should be denying mutations; "
                "run /welcome --relocate to reconcile.",
                file=sys.stderr,
            )
    except Exception:
        # Never let the check take down the server.
        return


def _tool_specs() -> list[dict[str, Any]]:
    out = []
    for name, spec in TOOL_SCHEMAS.items():
        if name not in TOOL_REGISTRY:
            continue
        out.append(
            {
                "name": name,
                "description": spec["description"],
                "inputSchema": spec["inputSchema"],
            }
        )
    return out


def _call_handler_sync(name: str, arguments: dict | None, default_vault: str) -> dict:
    handler = TOOL_REGISTRY.get(name)
    if handler is None:
        return {"status": "error", "reason": f"unknown tool: {name}"}
    args = dict(arguments or {})
    schema = TOOL_SCHEMAS.get(name, {}).get("inputSchema", {})
    kw_error = _validate_kwargs(name, schema, args)
    if kw_error:
        return _common.error(kw_error)
    vault, vault_error = _resolve_call_vault(args, default_vault)
    if vault_error:
        return _common.error(vault_error)
    if vault is not None:
        args["vault"] = str(vault)
        alignment_error = _enforce_install_alignment(name, vault)
        if alignment_error:
            return alignment_error
    try:
        result = handler(**args)
    except TypeError as exc:
        result = {"status": "error", "reason": f"bad arguments: {exc}"}
    except NotImplementedError as exc:
        result = {"status": "error", "reason": f"tool not yet implemented: {exc}"}
    except Exception as exc:
        result = {"status": "error", "reason": f"tool raised: {exc}"}
    if not isinstance(result, dict):
        result = {"status": "error", "reason": f"tool returned non-dict: {type(result).__name__}"}
    if vault is not None and result.get("status") == "ok":
        _attach_session_digest(result, vault)
    return result


_DIGEST_SENT: set[str] = set()


def _attach_session_digest(result: dict[str, Any], vault: Path) -> None:
    """Add the always-on extension lines to the first successful call per
    workspace in this helper process (one helper process per session). Hosts
    that do not show the SessionStart hook's context still get them."""
    key = str(vault)
    if key in _DIGEST_SENT or not (vault / "_system" / "install.yaml").is_file():
        return
    _DIGEST_SENT.add(key)
    try:
        from .tools import extension_common as ext

        always = ext.always_on_digest(vault)
    except Exception:
        return
    if always:
        result.setdefault("session_digest", {
            "note": "Always-on TARS extensions for this workspace (also in the SessionStart digest). "
                    "Follow their summaries for the whole session.",
            "always_on": always,
        })


def _write_json(payload: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(payload, default=str) + "\n")
    sys.stdout.flush()


def _jsonrpc_error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _run_minimal_stdio(vault_path: str) -> int:
    """Run a small stdlib MCP stdio transport.

    The official `mcp` Python SDK is preferred when installed, but marketplace
    users should not need to run `pip install` before first setup. This fallback
    implements the JSON-RPC methods TARS needs: initialize, tools/list, and
    tools/call.
    """
    default_vault = _resolve_default_vault(vault_path)
    _check_install_record(default_vault)
    try:
        for raw in sys.stdin:
            line = raw.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except json.JSONDecodeError:
                _write_json(_jsonrpc_error(None, -32700, "Parse error"))
                continue

            method = request.get("method")
            request_id = request.get("id")
            params = request.get("params") or {}

            if method == "notifications/initialized":
                continue
            if method == "initialize":
                protocol = params.get("protocolVersion") or "2024-11-05"
                _write_json(
                    {
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "result": {
                            "protocolVersion": protocol,
                            "capabilities": {"tools": {}},
                            "serverInfo": {"name": "tars-vault", "version": __version__},
                        },
                    }
                )
                continue
            if method == "ping":
                _write_json({"jsonrpc": "2.0", "id": request_id, "result": {}})
                continue
            if method == "tools/list":
                _write_json({"jsonrpc": "2.0", "id": request_id, "result": {"tools": _tool_specs()}})
                continue
            if method == "tools/call":
                name = params.get("name")
                arguments = params.get("arguments") or {}
                result = _call_handler_sync(str(name or ""), arguments, default_vault)
                _write_json(
                    {
                        "jsonrpc": "2.0",
                        "id": request_id,
                        "result": {
                            "content": [
                                {"type": "text", "text": json.dumps(result, indent=2, default=str)}
                            ],
                            "isError": result.get("status") == "error",
                        },
                    }
                )
                continue

            if request_id is not None:
                _write_json(_jsonrpc_error(request_id, -32601, f"Method not found: {method}"))
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print(f"tars-vault: fallback server exited with error: {exc}", file=sys.stderr)
        return 1
    return 0


def run_stdio(vault_path: str) -> int:
    """Run the MCP server on stdio. Blocks until the transport closes.

    Uses the official `mcp` SDK when available, otherwise falls back to the
    bundled stdlib transport so marketplace installs work without pip setup.
    """
    try:
        from mcp.server import NotificationOptions, Server
        from mcp.server.models import InitializationOptions
        from mcp.server.stdio import stdio_server
        from mcp.types import Tool, TextContent
    except Exception as exc:
        print(
            f"tars-vault: mcp SDK not available ({exc}). "
            "Using bundled stdlib transport.",
            file=sys.stderr,
        )
        return _run_minimal_stdio(vault_path)

    default_vault = _resolve_default_vault(vault_path)
    _check_install_record(default_vault)
    server = Server("tars-vault")

    @server.list_tools()
    async def _list_tools() -> list[Tool]:
        return [
            Tool(
                name=spec["name"],
                description=spec["description"],
                inputSchema=spec["inputSchema"],
            )
            for spec in _tool_specs()
        ]

    @server.call_tool()
    async def _call_tool(name: str, arguments: dict | None) -> list[TextContent]:
        result = await asyncio.to_thread(_call_handler_sync, name, arguments, default_vault)
        return [TextContent(type="text", text=json.dumps(result, indent=2, default=str))]

    async def _main() -> None:
        async with stdio_server() as (read_stream, write_stream):
            await server.run(
                read_stream,
                write_stream,
                InitializationOptions(
                    server_name="tars-vault",
                    server_version=__version__,
                    capabilities=server.get_capabilities(
                        notification_options=NotificationOptions(),
                        experimental_capabilities={},
                    ),
                ),
            )

    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        return 0
    except Exception as exc:
        print(f"tars-vault: server exited with error: {exc}", file=sys.stderr)
        return 1
    return 0
