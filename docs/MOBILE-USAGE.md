# Using TARS away from your desk

**The easiest way is your board** ([BOARD.md](BOARD.md)): open it on your phone,
tap off what is done, answer questions, copy drafts, and type or paste anything
for TARS. Say "set up my board" in Claude on your computer, then add the page
to your phone's home screen. The rest of this page is for capturing from other
places.

TARS keeps its state in a local Markdown workspace and does its work in
scheduled runs and in sessions on the machine that holds that workspace. Away
from your desk you do not drive TARS directly; you **capture** into a source the
sweep reads, and you **read** what scheduled runs prepared.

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

Scheduled `briefing-prepare` and `weekly-prepare` runs write draft briefings to
`journal/` before you start. Read them on any device that can see the
workspace files. The conversation half ("brief me") happens in your next
session, starting from that draft.

## Set it up

1. Choose job times in the `schedule` setting and say "set up my schedules"
   ([SETTINGS.md](SETTINGS.md)). A sweep two or three times a working day keeps
   captures fresh.
2. Make the workspace folder reachable from your phone if you want to drop files
   into `inbox/pending/` or read drafts; any file-sync service works because
   TARS only needs the files.
3. Connect the providers you capture into, and name the chats TARS may read
   ([CONNECT-YOUR-TOOLS.md](CONNECT-YOUR-TOOLS.md)).

## Limits

- Captures are processed at the next scheduled sweep, not instantly.
- Proposals need your yes, on the board or in a session, before they become tasks.
- The board's refresh needs your computer awake with Claude open.
- Do not put secrets in captures. TARS scans content against your guardrails
  before writing it and will not copy a blocked match into the workspace, but
  the source system still holds it.
