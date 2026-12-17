# Owner queue and `/pending`

Everything waiting on the owner lives in one private queue,
`_system/proposals.json` (never indexed, never sent to a provider). It holds
four kinds:

| Kind | What | Answered by |
|---|---|---|
| `question` | Something TARS needs to know to finish a step | answer text, or one of `options` |
| `confirm` | A held fact: it replaces or contradicts a note, decides something, or judges a person | yes, no, or a correction |
| `task` | A commitment or ask (proposal) | promote or dismiss |
| `discussion` | Something to raise with a person | discussed or dismiss |

Questions and confirmations are never tasks: never stage them in the tasks
provider, and never promote them.

## Staging (every workflow, attended or not)

When a workflow cannot settle something without the owner, stage it instead of
leaving it in the reply:

```text
mcp__tars_vault__proposals(action="stage", run_id=<sweep run id or a run label>,
  items=[{kind: "question", title: "Who owns the pricing review now?",
          context: "Status mail of 2026-12-15 names Robin; the project note names Sam",
          source: "email", source_link: <link>, on_answer: "Update the owner line of the project note",
          options: ["Robin", "Sam"], recommended: "Robin", skill: "learn",
          default_tier: "confirm"}])
```

- `title` is the question itself, one line. `context` says what prompted it,
  so the owner can answer without opening the source.
- `on_answer` says what TARS will do with the answer; `skill` is the skill
  that will do it (`learn` for memory, `meeting`, `tasks`, `maintain`, ...).
- `recommended` is the default. `default_tier` is `silent` only when applying
  the default would be a silent-tier write on its own (core → "Review gates
  and autonomy tiers"); a `confirm` item is always confirm tier.
- A `confirm` item names the note in `target` and the new fact in `title`.
- Staging the same question again (another sweep, another wording) bumps
  `seen_count` and `last_seen` instead of adding an entry (`repeated`).
- Caps: `queue.caps.per_run` new entries per run and `queue.caps.open` in all.
  When the queue is full, say so in the status line; never drop the item
  silently.

Unattended, the run's last line is only "N added to your queue" (staged plus
repeated), or "nothing added to your queue".

## Answering: "what's pending on me", `/pending`

1. **Catch up on runs that never staged.** `session_digest(action="unstaged")`
   returns scheduled runs from the last 30 days whose questions were never
   checked, including runs from before the queue existed and runs the sweep
   already digested. For each run, stage every one of its `candidates` that
   is a question or a held fact (`kind="question"` or `"confirm"`,
   `run_id` = its session id, `source` = "scheduled run", context from its
   `final_message`); repeats only bump the existing entry. Then
   `session_digest(action="checked", session_ids=[...])`. Once caught up this
   returns nothing. A run whose transcript is gone cannot be recovered
   (`transcripts_missing`); say so once.
2. `proposals(action="age")`: items open `queue.stale_days` (default 30) are
   re-asked once (shown with "asked again"); items re-asked and still
   unanswered after another `queue.stale_days` close as `no-answer`.
   `apply_default` lists the few that closed with a silent-tier default: hand
   each to its `skill` as a silent write citing the queue entry. Nothing
   confirm-tier is ever applied by default.
3. `proposals(action="pending")`: show `markdown` as it is. Items are grouped
   (questions, confirmations, task proposals, discussion points), numbered
   across groups, oldest first, each with its context, options, the
   recommended default and the source.
4. The owner answers in one reply, for example "1 Robin, 2 yes, 3 the second
   option, 5 skip, 6 promote". Map it to `resolve` calls by decision, passing
   `numbers` (from this listing) instead of ids:
   - questions and confirmations: `decision="answer"` with
     `answers={"1": "Robin", "2": "yes", "3": "moved to April"}`;
   - "skip": `decision="skip"`; "later": `decision="defer"` (restarts aging);
   - tasks: `decision="promote", approved=true` (then create them in the tasks
     provider), discussion points: `decision="discussed"`.
   An option named by position ("the second option") becomes that option's text.
5. Each answered item comes back with a `route`: load that skill's reference
   and apply the answer through its review gates. The owner's answer approves
   that item only; a correction ("no, it is Lee") is a new silent-tier fact
   from the owner.
6. Close with one line: answered, skipped, deferred, still open.

Ambiguous replies ("yes to all"): confirm the reading once before resolving.

The daily briefing shows the open count and the top three
(`proposals(action="pending", limit=3)`); the answer skill flags an open
question or confirmation about the subject it was asked about.
