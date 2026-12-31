# Using TARS away from your desk

**Use your board** ([BOARD.md](BOARD.md)). Say "set up my board" in Claude on your
computer, open the link on your phone and add the page to the home screen. There you
can close items, answer questions, ask one, copy drafts, and keep notes from a call:
type or dictate a few lines, and follow-ups come back for your yes or no.

<img src="images/board-note-phone.png" alt="On a phone: a box to keep notes from a talk, with a few dictated lines in it" width="250">

If you allowed the page to start runs, TARS works on your taps about a minute later.
Otherwise they wait for the next scheduled run. Either way your computer has to be
awake with Claude open, because TARS works there and not on the phone.

The rest of this page is for capturing from other places.

## Capture

Anything you send to a swept source is picked up by the next `maintain sweep`
(see [CAPTURE.md](CAPTURE.md)):

| Where you put it | What the sweep does |
|---|---|
| A file in `inbox/pending/` (through any sync service that reaches the workspace folder) | Short notes are extracted for facts and proposals; long transcripts go whole to the meeting workflow |
| A conversation listed in your messages provider's declared `scope` | Read once per run; clear commitments and asks are tracked, unclear ones wait for your yes |
| Mail to yourself, from an address the sweep treats as relevant | Triaged on metadata, read within the read budget |
| A recording in your meeting-recording provider | Handed to the meeting workflow, unattended variant |

Facts you state are applied by tier; tasks that are clearly yours
are tracked, and everything else waits for your yes. Nothing is sent or posted on your behalf.

## Read

The first `board-refresh` run of the day prepares the board and writes the briefing
note to `journal/`. Without a board, `briefing-prepare` and `weekly-prepare` write the
note. Read it on any device that can see the workspace files.

## Set it up

1. Choose job times in the `schedule` setting and say "set up my schedules"
   ([SETTINGS.md](SETTINGS.md)). With a board, two or three `board-refresh`
   runs a working day are enough: later runs are light and stop when nothing is new.
2. Make the workspace folder reachable from your phone if you want to drop files
   into `inbox/pending/` or read drafts; any file-sync service works because
   TARS only needs the files.
3. Connect the providers you capture into, and name the chats TARS may read
   ([CONNECT-YOUR-TOOLS.md](CONNECT-YOUR-TOOLS.md)).

## Limits

- Captures in other places are processed at the next scheduled run, not instantly.
- Proposals need your yes, on the board or in a session, before they become tasks.
- Do not put secrets in captures. TARS scans content against your guardrails
  before writing it and will not copy a blocked match into the workspace, but
  the source system still holds it.
