# Board: refresh

The full refresh runs the work that feeds the board, in five steps the owner
can follow on the page. `S` below is the page's slug from `status`.

## Writing to the page

`build` and `refresh` return `files`: pass them as they are to the host tool
that writes database documents from local files, in one call. Then record what
the write returned: `board(action="published", versions={path: version})`.

- If the host refuses to read those files, read each one and write its content
  with the tool that takes documents directly, unchanged.
- A version conflict means another run wrote first. Read the current versions
  of `board/*` and call `published` with them and `only_versions=true`, then
  build and write again. Do this once; if it fails again, stop with `failed`.
- `removed_secrets` above 0: say in the ending how many values were left out.

## Full refresh

1. **Applying your taps.** Read the whole `taps` collection and
   `refresh/request`. `board(action="refresh", state="start",
   request=<the request's id>)` and write. Then `board(action="apply",
   taps=[...])` with the documents as read. Work through `routes`: hand each to
   its `skill`, then `settle` it. A `tell` route is a normal request: route it
   by content. Routes left from an earlier run are in the list too: try them
   again.
2. **Checking your calendar.** `state="step", step=2`, write. Read today and
   the next 14 days from the `calendar` provider.
3. **Reading mail and messages.** `step=3`, write. Run the sweep
   (`skills/maintain/references/sweep.md`) within its budgets, sent mail
   included.
4. **Closing what is finished.** `step=4`, write. When open entries carry an
   `external_id`, read those tasks from the tasks provider and call
   `proposals(action="reconcile", provider_items=[{id, title, done}])`; pass
   `provider_items_complete=true` only for a complete listing. What was
   finished there closes here (`finished`). `conflicts` were reopened here:
   reopen them there. If the provider cannot be read, note it and go on. When the owner's own sent
   message or a finished record settles an open item, close it:
   `proposals(action="resolve", decision="done", ids, note=<what settled it>)`
   and list it in `log`. Only on clear evidence for that same item; when in
   doubt stage a question ("Is this finished?").
5. **Writing briefs and drafts.** `step=5`, write. Prepare the daily briefing
   (`skills/briefing/references/daily.md`, prepare half), then
   `board(action="prepare", ...)` as `references/content.md` describes.

Finish: `board(action="refresh", state="done")`, then `board(action="build")`,
write, `published`. Last, delete from the page every tap document that `apply`
reported on (any status), with the versions you read. Deleting them before the
new documents are written would make handled items flash back.

## Taps on linked tasks

A route with `external_id`, or a `ref` such as `tasks:<id>`, is about a task
another system holds. Through the tasks skill and its loaded extension:

- `handled`, `done`: mark it done there. `dismiss` or `drop`: close it there
  the way the extension says, with the owner's reason if it can hold one.
  `reopen`: open it again.
- The tap is the owner's approval for that one task, attended or not. Change
  only its completion, never its title, date or owner, and no other task.
- `settle` the route only after the provider confirms the change. If it fails
  or no provider is available, `settle(failed={id: why})`. Never report it done.

## When something fails

- One source could not be read: carry on, and finish with `state="partial"` and
  a `note` in plain words ("Mail could not be read"). Give that source
  `state: "missing"` in `day.sources`.
- The run cannot go on: `state="failed"` with a `note`, write, stop.
- Never leave a refresh running. The page treats one without news for 30
  minutes as stopped early.
- Another refresh is running (`status` → `refresh.state` is `running` and
  `updated_at` is under 30 minutes old): do not start a second one, unless
  `refresh/request` has `again: true` and is newer than `updated_at`. The owner
  saw no news for 10 minutes and asked to start over.

Unattended, everything here follows core → "Unattended runs". Routes that need
the owner's words are staged as questions, then settled.

## Short update

For `update`, and at the end of a sweep, a prepared briefing, a processed
meeting or an answered `/pending` when a board is connected:

1. Read `taps`; if there are any, `apply` and work through the routes.
2. `board(action="build")`; if `files` is only `board/meta` and no tap was
   applied, stop: nothing changed.
3. Write, `published`, delete the applied taps.

It reads no other source and shows no progress.
