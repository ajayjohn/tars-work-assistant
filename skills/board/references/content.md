# Board: what to write

The helper already lists everything open. `prepare` adds what only judgement
can: the headline, what comes first, the story behind an item, and drafts.
Write for someone who has ten seconds. No jargon, no system names, no numbers
that do not change what the owner does.

## Day

- `title`: one sentence about the shape of today, under 60 characters. "One
  clash, then a clear afternoon." Not "Daily briefing".
- `sub`: the one other thing worth knowing.
- `events`: today's meetings with `start` and `end` in 24-hour time. Leave out
  declined ones, holds and lunch. `clash: true` on both sides of an overlap,
  each pointing to the same clash item.
- `sources`: each source with how far it was read. Say plainly what was missed.
- `moved`: up to three things that changed since yesterday and matter.
- `ahead`: up to six dated things in the next weeks.

## Items

Pass `ref` (the queue id or note path) when the item already exists, so it is
enriched, not doubled. A free-standing item (a clash, a meeting brief) gets a
stable `key`, the same one in every run. For an item another system holds, use
`ref: "tasks:<its id>"`, so a tap is passed on to the tasks skill.

**Keys.** `board(action="status")` lists the `keys` on the board and what was
recently `closed`. Reuse a key for the same thing. Put the date in the key of
something that belongs to a day (`clash-2027-01-08-1100`), so next week's clash
is a new item.

**What the owner closed stays closed.** `prepare` returns such items in
`skipped`; leave them. A new title, date or set of options does not bring one
back, and should not. When someone asked again after that date, prepare the item
once more with `asked_again: true` and say in `body` what is new. The same
goes for a suggested focus area the owner turned down. To take back something
you prepared by mistake: `prepare(remove=[<key or ref>])`.

After a choice on work that is still open, the item stays with "You chose ..."
and its options are not shown again. Draft what they chose.

- `section: "first"` for at most eight items: someone is blocked, it is due
  today, or it cannot wait until tomorrow. List them in the order you would do
  them. `later` for useful but not urgent; `ahead` for work prepared early.
- `title`: what it is about, with the person's name ("Ines needs the price
  list"). `sub`: why now, or what is ready.
- `body`: the story in one to three short paragraphs. What was asked, what
  happened since, what is still open. State what you could not find out.
  Never number points inside a sentence: two or more go in a list (see Format).
- `facts`: what helps decide. Quote exact words where the wording matters.
- `options` when there is a real choice: at most four, each something TARS can
  then do or draft; mark one `suggested` and say why in its `note`.
- `links`: the original message or document (https only).
- Meetings (`kind: "meeting"`, `time`): what it is for, what was agreed last
  time, what to raise.

## Format

`body`, `facts`, an area's `summary` and a suggested area's `why` take simple
Markdown: a blank line between paragraphs, `- ` or `1. ` lists on their own lines, `**bold**`, `*italic*`,
`` `code` `` and `[label](https://...)`. No tables or headings. Lead with one
sentence, then the list, each point starting with the person or thing in bold.
Number the points when an option refers to them ("only item 1"). Titles, `sub`,
`line` and an item's `why` stay one plain line. Drafts are plain text: the owner copies them.

## Drafts

A draft for every reply in `first` and for documents the owner promised. In the
owner's voice (`skills/communicate/`), complete, with no placeholders; when a
fact is missing, ask for it in `body` instead of inventing it. When the mail
connection can create drafts, also save it there and link to it. Saving a
draft is fine without asking; sending never is.

## People and work

- `people`: a `line` such as "1:1 on Thursday". Things to raise belong in the
  queue as `discussion` points, so the owner can tick them off; use `raise`
  only for a remark that needs no tick.
- What a person promised the owner is a queue task with `owed_by: "them"`.
- `work.areas`: only when `resolve_capability("focus-areas")` names another
  system: its open focus areas, each with a stable `id` such as
  `"focus-areas:<its id>"`. Workspace notes are read by the helper.
- `work.suggested`: a new focus area only when it has several open items, has
  lasted more than a week, and the owner is answerable for the outcome. Say
  which of these hold in `why`. `left_out`: what came close, and why not.
- `work.sees`: facts per focus area. Never a verdict: the owner sets the status.
- `log`: one line per source or action.
