# Your day board

The board is one private page with your day, the people waiting on you, the
work you promised and what TARS did. You can use TARS from it most days: read,
tap, copy a draft, done. It works on a computer and on a phone.

## Get it

1. Set up TARS with `/welcome` ([GETTING-STARTED.md](GETTING-STARTED.md)).
2. Say: **set up my board**. TARS tells you what goes on the page and asks once.
3. Open the link. On a phone, add the page to your home screen.

A new board is nearly empty and names one next step at a time: connect a
calendar, connect your mail, let TARS run on a schedule, name what you are
responsible for. Each comes with the words to say. You can also paste meeting
notes on the **TARS** page and refresh.

## The four pages

| Page | Look here for |
|---|---|
| **Day** | What needs you first, quick questions, prepared meetings, what changed. The landscape rises where your calendar is full |
| **People** | Who waits on whom. **Start the 1:1** shows only that person's list, so you can share your screen |
| **Work** | What you promised, on a timeline, and your focus areas with the status you give them |
| **TARS** | What it picked up without asking, what it did, and a place to paste notes |

## What you can do

- **Tap the circle** when something is done, wherever you did it. TARS stops
  tracking it. **Undo** appears for a few seconds. It stays gone after every
  refresh, and comes back only if someone asks you again.
- **Open an item** for the story, the choices and the links to the original.
  Lists, bold text and links that TARS writes are shown formatted.
- **Copy a draft**, change it, and send it yourself. TARS never sends anything.
  Your changes are kept, also on your other devices.
- **Ask me later** puts a question away until tomorrow.
- **Not worth tracking** asks for a reason, so you see less like it.
- **Tell TARS anything** in the box at the bottom. Long text goes to your inbox
  as notes to process.

TARS applies your taps the next time it runs. If an item changed in the
meantime, your choice is not used and the board tells you.

If you keep tasks in another tool that TARS is connected to, closing a linked
task on the board also closes it there at the next run, and finishing it there
closes it on the board. If TARS could not update the other tool, the board says
so and TARS tries again. Tasks TARS only tracks for you have no copy in the other
tool until you ask for one.

## Refresh

The board updates when a scheduled run finishes. The refresh button at the top
starts all of that work now: your taps, calendar, mail and messages, closing
what is finished, new briefs and drafts. **It can take several minutes**, and
it counts toward your Claude usage and the day's mail reading limit. The button
shows the step it is on and a check mark when it is done. You can keep using the
board meanwhile; a draft you are editing is not replaced.

Your computer has to be awake with Claude open. If the button says
**Waiting for TARS**, say **refresh my board** in Claude to start it at once.

| The board says | What to do |
|---|---|
| Waiting for TARS | Wake the computer and open Claude, or say "refresh my board" |
| Partly refreshed | One source could not be read; the message names it. Try again later |
| Refresh stopped early | Tap refresh again |
| Refreshing, but no news for 10 minutes | Tap it and choose **Start again** |
| TARS missed its last run | Say "refresh my board"; if it happens again, "check my TARS install" |
| This is Monday's board | It has not run since. Refresh it |

## When you still talk to TARS in Claude

The board covers the daily loop. Use a session to think something through,
prepare a document, process a long meeting together, or change how TARS works.

## Privacy

The page is stored in your own Claude account, and only you can open it. It
holds names, short summaries, quotes and drafts; your workspace files stay on
your computer. Card numbers, tax numbers and keys that your guardrails block
are removed before anything is written. Do not share the page: write a separate
document for other people. To stop, say "disconnect my board" and delete the
page from your Claude account.

## For contributors

- The page is `templates/board/index.html`: one file, no data, nothing loaded
  from elsewhere. TARS writes `board/*` to its database; the page writes `taps/*`,
  `drafts/*`, `refresh/request` and `prefs/tour`.
- `mcp__tars_vault__board` composes the documents and applies the taps. It makes
  no network calls. State is in `_system/board.json`.
- `python3 tests/board/preview.py` builds a demo with a fictional person's data
  in `.dev/board/demo.html`. `python3 tests/test_board_page.py` uses it at four
  widths when Chrome is installed.
