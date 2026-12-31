# Owner queue and `/pending`

Everything waiting on the owner lives in one private queue,
`_system/proposals.json` (never indexed, never sent to a provider). It holds
four kinds:

| Kind | What | Answered by |
|---|---|---|
| `question` | Something TARS needs to know to finish a step | answer text, or one of `options` |
| `confirm` | A held fact: it replaces or contradicts a note, decides something, or judges a person | yes, no, or a correction |
| `task` | A commitment or ask: `tracked` when it is clearly the owner's, otherwise waiting for a yes | track, promote, done, handled or dismiss |
| `discussion` | Something to raise with a person | discussed or dismiss |

Questions and confirmations are never tasks: never stage them in the tasks
provider, and never promote them.

## Tracking tasks without asking

The setting `tasks.tracking` is `auto` by default: a task that is clearly the
owner's is held as `tracked` as soon as it is staged. It asks nothing of the
owner, and it changes nothing outside the private queue: only `promote` (with
the owner's yes) creates an item in a tasks provider. The helper decides from
what you declare, and anything incomplete waits for a yes:

```text
{kind: "task", title: "Send Robin the pricing summary", person: "Robin",
 due: "2026-12-18", source: "email", source_link: <link>,
 evidence: "Can you send me the pricing summary by Friday?",
 yours: true, involves: []}
```

- `yours` is true only when the owner promised it ("I'll send it") or was
  asked by name and is the one to do it. A group ask, a guess, someone else's
  task, or mail the owner was only copied on is not.
- `involves` lists `money` (spending, contracts, pay), `people` (hiring,
  performance, roles) and `outsiders` (anyone outside the organisation), or is
  `[]` when you checked and none applies. Leaving it out means unchecked, so
  the item waits.
- `evidence` is the exact words, not a summary. Give `due` (absolute) or, when
  there is no date, `window` ("early January"). Never invent either.
- The reply says what is `tracked` and what is `waiting`, with why.

"Ask before tracking" sets `write_setting("tasks.tracking", "ask")`; "track
without asking" sets it back to `auto`.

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
  so the owner can answer without opening the source. Keep it to what decides
  the answer, not how the run went. Two or more points go in a Markdown list,
  one per line (`"Possible asks:\n1. **Robin**: ...\n2. **Sam**: ..."`), numbered
  when an option refers to them; never "(1) ... (2) ..." inside a sentence.
- `on_answer` says what TARS will do with the answer; `skill` is the skill
  that will do it (`learn` for memory, `meeting`, `tasks`, `maintain`, ...).
- `recommended` is the default. `default_tier` is `silent` only when applying
  the default would be a silent-tier write on its own (core → "Review gates
  and autonomy tiers"); a `confirm` item is always confirm tier.
- A `confirm` item names the note in `target` and the new fact in `title`. When
  one value replaces another, give `old` and `new`, each with its date
  (`old_at`, `new_at`) and source (`old_source`, `new_source`).
- A question about something TARS cannot see also carries `gap`, `assume` and
  `expires`: follow `context.md`. It closes on its own date as `assumed`.
- Staging the same question again (another sweep, another wording) bumps
  `seen_count` and `last_seen` instead of adding an entry (`repeated`).
- Something the owner closed does not come back from the same source. When a
  different message asks again it does, and `previously` says how it was
  closed: tell the owner. Pass `asked_again: true` only when the owner raises
  it again themselves. An answered question and an approved task count as
  closed.
- A rejection with `similar_to` means the same source already gave a task in
  nearly the same words, and it is closed. When yours is a different ask (the
  same feedback for another person), stage it again with `distinct: true`;
  otherwise leave it.
- Caps: `queue.caps.per_run` new entries per run and `queue.caps.open` in all.
  When the queue is full, say so in the status line; never drop the item
  silently.

Unattended, the run's last line is only "N added to your queue" (staged plus
repeated), or "nothing added to your queue".

## Answering: "what's pending on me", `/pending`

0. With a connected board (`board(action="status")`), apply the taps waiting on it
   first (`skills/board/references/update.md`, "Short update"), so nothing the owner
   already answered there is asked again here.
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
   Tasks tracked since the last full listing follow under "Picked up without
   asking", numbered on. They need no answer: silence keeps them.
4. The owner answers in one reply, for example "1 Robin, 2 yes, 3 the second
   option, 5 skip, 6 promote". Map it to `resolve` calls by decision, passing
   `numbers` (from this listing) instead of ids:
   - questions and confirmations: `decision="answer"` with
     `answers={"1": "Robin", "2": "yes", "3": "moved to April"}`;
   - "skip": `decision="skip"`; "later": `decision="defer"` (restarts aging);
   - tasks: "track" or "yes": `decision="track"`; "add it to my task list":
     `decision="promote", approved=true` (then create it in the task store);
     discussion points: `decision="discussed"`;
   - "done": `decision="done"`; "handled", "already sorted", "dealt with it in
     a call": `decision="handled"`, for any kind of item. Take the owner's word:
     no evidence of something is not a sign it is unfinished. Handled closes the
     item and says nothing about whether it was worth raising;
   - "drop", "not mine", "stop tracking this": `decision="dismiss"` with the
     `reason` the owner gave (`not-mine`, `not-worth-it`, `duplicate`, `wrong`,
     `too-late`, `other` plus `note`). Do not press for one;
   - "undo", "bring back": `decision="reopen"` with the item's id.
   When `next` says so, close (or reopen) the same item in the tasks provider.
   An option named by position ("the second option") becomes that option's text.
5. Each answered item comes back with a `route`: load that skill's reference
   and apply the answer through its review gates. The owner's answer approves
   that item only; a correction ("no, it is Lee") is a new silent-tier fact
   from the owner.
   `notices` (a restored queue file, or tracking being new) are already in the
   Markdown and show once; do not drop them.
6. Close with one line: answered, skipped, deferred, still open.

Ambiguous replies ("yes to all"): confirm the reading once before resolving.

The daily briefing shows the open count and the top three
(`proposals(action="pending", limit=3)`), with how many tasks were picked up;
the answer skill flags an open
question or confirmation about the subject it was asked about.

## Who owes it, and where it belongs

When a person promised the owner something, stage a `task` with
`owed_by: "them"`, that `person`, the exact words and a source. It is tracked
like the owner's own work and shows as theirs. Add `area` (the focus area's
name) when it is plain which one an item belongs to.

## The board

When `board(action="status")` says a page is connected, finish with the short
update in `skills/board/references/update.md`, so the owner sees the result
there too. Inside a full board refresh skip this: that run updates it.
