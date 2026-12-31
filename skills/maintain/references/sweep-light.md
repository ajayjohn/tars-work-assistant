# Sweep: the light path

For a board run with `mode: "light"`. It picks up what changed since the last
run and stops as soon as there is nothing. `sweep.md` is the full sweep; load a
section of it only when a step below names one.

## What it leaves out

- `sessions`: no session is read. The morning run catches up on them.
- `meeting-recording`: list recordings only for meetings that ended since the
  last run. When no meeting ended, do not call the provider.
- Anything `decide` did not return: do not open it, recheck it or rewrite it.

## Steps

1. `board(action="begin")` already started the sweep run: use its `sweep.run_id`.
   Do not call `sweep_state(action="start")` again.
2. List each source once from its watermark: ids, times, senders and titles
   only. Pass the listings to `board(action="decide")`, with `complete: true` only
   when nothing was cut off.
3. `nothing_new: true`: finish the sweep as in step 6 and end the run. Write
   no text and read nothing else.
4. Otherwise work only on the ids in `new`, `changed` and `gone`. Triage them
   (`sweep_state(action="triage", run_id, source, items)`), and call
   `sweep_state(action="spend", purpose="sweep")` before each body. The limit is
   `sweep.light_reads` (5) for the whole run, and the helper enforces it: when it
   says no, stop reading. Read first what comes from the manager, a one-to-one
   person or someone who is waiting. Never override.
5. Extract and stage as `sweep.md`, "Extract", says. `record` only the items you
   decided.
6. `sweep_state(action="finish")` with the watermark at the last recorded item,
   `ahead` for what is left, and `status="partial"` when anything is.

## What was not read

An item you did not get to is never treated as empty or dealt with. Pass it in
`carried={source: [ids]}` when the board run ends, with `state="partial"` and a
note in plain words ("4 mails not read yet"). It stays new, so the next run
starts with it. A source that refused or cut off its listing is named the same
way. Do not guess from a title what an unread message says.
