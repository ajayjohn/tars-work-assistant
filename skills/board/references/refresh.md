# Board: refresh

One run, sized by what is new. `S` below is the page's slug from `status`.
Nothing is read or written about something that did not change.

## Modes

| Mode | When | Does |
|---|---|---|
| `morning` | first run of the day | everything: all sources, briefs, drafts, the briefing note |
| `light` | later runs | lists the sources, works only on what is new, then stops |
| `taps` | the owner tapped or asked something | works through the taps, reads no source it does not need for them |
| `check` | "Check for news" on one item | reads up on that item only |
| `rebuild` | "rebuild my board" | as `morning`, and writes every text again |

The page or the helper chooses the mode. Pass `mode` only when the owner asked for
one in words.

## 1. Begin

Read from the page in one go: all of `taps`, `refresh/request` and
`prefs/opened`. Then:

```text
board(action="begin", request=<refresh/request as read, or leave out>,
      opened=<prefs/opened.at, or leave out>, auto=<true for a scheduled run>,
      sources=[<the source names you will list>])
```

- `started: false`: end the run. Write nothing, read no source. `running` means
  another run is at work; the owner may ask to start over (`again=true`).
- Load the extensions in `extensions`, write `files` to the page, and use what
  `begin` returned (`open`, `settings`, `routes`, `sweep`) instead of reading it
  again. `offered` says an offer about schedules was put in the queue: say nothing.

## 2. Taps

`board(action="apply", taps=[...])` with the documents as read. Then work through
`routes` as "Routes" below says. In mode `taps` go to step 6 next; in mode
`check` do the check first (`act: "check"` below; `item` is in the `begin` reply).

## 3. List and decide

List each source once: ids, times, senders and titles, no bodies. Calendar: today
and the next 14 days. Mail, sent mail and chats: from the watermarks. Then
`board(action="decide", listings={source: {items: [{id, at, state}], complete,
whole}})`. `complete: true` only when nothing was cut off; `whole: true` for a
calendar listing that holds every entry. For a calendar put the start, end and
organiser in `state`, so a moved meeting counts as changed.

- `nothing_new: true`: do what `next` says and end the run. Quiet runs are the
  normal case, not a failure.
- A listing that failed: name it in `sources_failed` when the run ends.

## 4. Read and close

- `morning`, `rebuild`: run `skills/maintain/references/sweep.md` within its budgets.
- `light`: follow `skills/maintain/references/sweep-light.md` instead. Never load
  the full sweep for it.
- Open entries with an `external_id`: read those tasks from the tasks provider and
  call `proposals(action="reconcile", provider_items=[{id, title, done}])`;
  `provider_items_complete=true` only for a complete listing. `conflicts` were
  reopened here: reopen them there.
- When the owner's own sent message or a finished record settles an open item:
  `proposals(action="resolve", decision="done", ids, note=<what settled it>)`, and
  list it in `log`. Only on clear evidence for that same item; in doubt, stage a
  question ("Is this finished?").
- What no source shows: `skills/core/references/context.md`, with what you listed as
  `seen`. Two or more pieces of evidence that belong together:
  `proposals(action="insights")`.

## 5. Write

`board(action="prepare", ...)` as `content.md` describes. In a `light` run pass only
the items, people and parts of the day that changed; what you leave out stays as it
is. In a `morning` run also write the briefing note
(`skills/briefing/references/daily.md`, "When the day is already prepared").
On the first work day of the week prepare the week as well.

## 6. Finish

1. `board(action="refresh", state="done")`, or `state="partial"` with a plain
   `note`, `carried={source: [ids]}` for what you did not get to, and
   `sources_failed={source: why}`. Carried items stay new for the next run.
2. `board(action="build")`, write `files`, `published`.
3. Last, delete from the page every tap document `apply` reported on (any
   status), with the versions you read. Deleting them earlier would make handled
   items flash back.

**Publish as you go.** In a `morning` run also build and write after the taps and
after the calendar, so the owner sees the day before the mail is read. Report
progress with `board(action="refresh", state="step", step=N)`; `begin` returned the
names of the `steps`.

## Writing to the page

`build`, `begin` and `refresh` return `files`: pass them as they are to the host
tool that writes database documents from local files, in one call. Then
`board(action="published", versions={path: version})`.

- If the host refuses to read those files, read each one and write its content
  with the tool that takes documents directly, unchanged.
- A version conflict means another run wrote first. Read the current versions of
  `board/*`, call `published` with them and `only_versions=true`, then build and
  write again. Once; if it fails again, stop with `failed`.
- `removed_secrets` above 0: say in the ending how many values were left out.

## Routes

Load `references/routes.md` when `routes` is not empty.

## When something fails

- One source could not be read: carry on and finish as `partial` with a note in
  plain words ("Mail could not be read"), and give it `state: "missing"` in
  `day.sources`.
- The run cannot go on: `state="failed"` with a `note`, write, stop.
- Never leave a refresh running. The page treats one without news for 30 minutes
  as stopped early.

Unattended, everything here follows core → "Unattended runs". Routes that need the
owner's words are staged as questions, then settled.
