# Your day board

One private page with your day, the people waiting on you, the work you promised and
what TARS did. Most days it is all you need: read, tap, copy a draft, done. It works
on a computer and on a phone.

## Get it

1. Set up TARS ([GETTING-STARTED.md](GETTING-STARTED.md)).
2. Say **set up my board**. TARS tells you what goes on the page and asks once.
3. Open the link. On a phone, add the page to your home screen.

A new board is nearly empty and names one next step at a time, with the words to say.

![A new board: nothing needs you yet, and one card offers to connect a calendar](images/board-first-day.png)

## The four pages

| Page | Look here for |
|---|---|
| **Day** | What needs you, prepared meetings, what changed. The landscape rises where your calendar is full |
| **People** | Who waits on whom. **Start the 1:1** shows only that person's list, so you can share your screen |
| **Work** | What you promised, on a timeline, and your focus areas |
| **TARS** | Past answers and results, what TARS watches, preferences, and a place to paste notes |

An item opens on top of the page you are on. Closing it takes you back.

## The review

**Needs you** holds up to seven items, each with why it is there. The rest waits under
**If you have time**. When you reach the end, the board says so, and names any source
it could not read in full.

- **One at a time** shows one item after another. **Skip** leaves it on the list.
- **Select** closes or postpones several at once. Questions and choices are left out,
  because each needs its own answer.
- **New** and **Updated** mark what you have not seen. Only a changed date, person,
  time or choice, or a real development, counts as an update; new wording does not.
  Opening an item clears the mark on all your devices.
- **Since you last looked** sums up what was added, changed and closed.

![The board at midday: items marked New and Updated, and a card with what changed since the last visit](images/board-midday.png)

## With one item

| You want to | Do this |
|---|---|
| Close it | Tap the circle, or **Handled**. It does not matter where you dealt with it |
| Put it away | **Later**: tomorrow, next week, or before you next meet that person |
| Say it is not needed | **Not needed**, with a reason, so you see less like it |
| Ask about it | Type a question in its box. The answer appears on the item |
| Check for news | **More**, **Check for news**. TARS reads up on that item only |
| Add a follow-up, change the date, file it under a focus area | **More** |
| Correct it | **More**, **Something here is wrong**. TARS corrects its notes and shows what it changed |
| Reply | Copy the draft, change it, send it yourself. TARS never sends anything. Your edits are kept on all your devices |

When two sources disagree, both versions are shown side by side with their dates.

**Undo** appears for a few seconds after a tap. What you close stays closed after every
refresh, and comes back only if someone asks you again.

**In progress** lists what you asked for: saved, being worked on, or failed with the
reason and **Try again**. "Done" for a task in another tool appears only after that tool
confirmed it.

## Meetings and people

A prepared meeting says what it is for, what you agreed last time, what to raise and
who owes what. If it moved, it says so. Once it is over, the same page has a box for
notes: decisions, promises, or where the transcript is. Follow-ups come back for your
yes or no. **End** in the 1:1 view asks the same; stop sharing your screen first.

![The 1:1 view: one person's list with what to raise and what you owe them](images/board-one-to-one.png)

What someone owes you stays quiet until it is late or holds something up.

## Focus areas

You set the status; TARS never does. It shows the next milestone, what is in the way
and the decisions, and says for each line whether it came from you, from your task
list or from its own reading.

![The Work page: a timeline of promises above the list of focus areas](images/board-work.png)

## In the evening

From late afternoon the board may ask about things TARS cannot see: a call with no
notes, a promise past its date. At most three a day, never the same one twice.
Answer with one tap or a sentence, or don't. Each question says what TARS assumes
without an answer, and an assumption is never saved as a fact. **Don't ask about this
kind** makes that kind rare.

**Worth knowing** is a note that joins two or more things TARS read. At most two a day.

![The board in the evening: the review is done and one card asks about a meeting without notes](images/board-evening.png)

## Keeping it current

You rarely need to refresh. The board updates by itself:

- **On your schedule.** The first run of the day prepares it. Later ones look for
  changes and stop when there are none.
- **After you ask something.** About a minute later, if the page may start runs.
- **When you open it** and the last run was missed or is hours old.

There are at most six automatic runs a day (`board.auto_runs_per_day`), and none on
days you are away. **Refresh** at the top always works. It can take several minutes and
counts toward your Claude usage. Your computer has to be awake with Claude open.

The page can start runs only if you allowed it during setup. Without that, your taps
wait for the next scheduled run, or say **apply my board taps** in Claude.

| The board says | What to do |
|---|---|
| Waiting for TARS | Wake the computer and open Claude, or say "refresh my board" |
| Partly refreshed | One source could not be read; the message names it. Try again later |
| Refresh stopped early | Tap refresh again |
| Refreshing, but no news for 10 minutes | Tap it and choose **Start again** |
| TARS missed its last run | Say "refresh my board"; if it happens again, "check my TARS install" |
| This is Monday's board | It has not run since. Refresh it |
| This changed after you opened it | Your choice was not used. Look again and choose |

## The TARS page

- **Find an answer or result**: search what TARS answered, made and closed with you.
- **What TARS watches**: each source, when it was last read in full, and what TARS
  cannot see.
- **Preferences**: how long the review is, whether clear tasks are tracked without
  asking, how many questions a day and when, and how many runs start by themselves.
- **What TARS has learned about you**: correct a line, or make TARS forget it.

## Tasks in another tool

If TARS is connected to your task tool, closing a linked task or changing its date on
the board does the same there, for that task only. Finishing it there closes it here.
Tasks TARS only tracks for you have no copy in the other tool until you ask for one.

## When you still talk to TARS in Claude

To think something through, prepare a document, process a long meeting together, or
change how TARS works. Results you make there are kept on the TARS page. **More**,
**Copy it, to continue in Claude** takes an item with you.

## Privacy

The page is stored in your own Claude account, and only you can open it. It
holds names, short summaries, quotes and drafts; your workspace files stay on
your computer. Card numbers, tax numbers and keys that your guardrails block
are removed before anything is written. Do not share the page: write a separate
document for other people. To stop, say "disconnect my board" and delete the
page from your Claude account.

## For contributors

- The page is `templates/board/index.html`: one file, no data, nothing loaded from
  elsewhere. TARS writes `board/*` to its database; the page writes `taps/*`,
  `drafts/*`, `prefs/*` and `refresh/request`.
- `mcp__tars_vault__board` composes the documents and applies the taps. It makes no
  network calls. State is in `_system/board.json`.
- `python3 tests/board/preview.py` builds a demo with a fictional person's data in
  `.dev/board/demo.html`. `python3 tests/test_board_page.py` uses it like a person
  would, at four widths and three times of day, when Chrome is installed.
- `python3 tests/board/screenshots.py` makes the pictures in `docs/images/` again.
