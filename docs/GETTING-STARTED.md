<!-- Copyright 2026 Ajay John. Licensed under PolyForm Noncommercial 1.0.0. See LICENSE. -->

# Getting started with TARS

TARS is a work assistant that runs inside Claude and keeps what it learns in one
folder on your computer. Setup takes you from an empty folder to a page with your
real day on it. You can stop after any step and continue later.

## Before you start

You need:

- Claude Code or Claude Cowork
- Python 3.10 or newer
- a folder for TARS. The suggestion is `~/Documents/TARS Workspace`

The folder holds plain text files that you can open in any text editor. Obsidian
is optional; if you do not know what it is, ignore it.

## Install

1. In Claude, add this repository as a plugin marketplace and install `tars`. Or
   clone the repository and install the plugin from the local copy.
2. Restart Claude.
3. Say **set up TARS**, or type `/welcome`.

No extra Python packages are needed. Better search is optional:
`pip install -r requirements-search.txt`.

## Set up

Say **continue TARS setup** at any time. TARS looks at what is already there and
goes on from the first open step. Say "skip" to pass over a step; TARS tells you
what you miss.

| Step | What happens | Without it |
|---|---|---|
| **1. Basics** | Folder, name, role, company, time zone | TARS cannot start |
| **2. Your tools** | You say what you use for calendar, mail, chat, tasks, recordings and documents. TARS shows each as Working, Needs you, or Not used | TARS only knows what you paste |
| **3. Prove each one** | One small read per tool: "I can see 6 meetings tomorrow. Right?" It counts as Working after your yes | You find out later that something is not connected |
| **4. Build what is missing** | For a tool with no ready connection, TARS takes the first of five routes that fits. See [CONNECT-YOUR-TOOLS.md](CONNECT-YOUR-TOOLS.md) | You paste or export from that tool |
| **5. People and chats** | TARS suggests your manager, direct reports, 1:1s and your company's mail domains. You correct the list. You also name the chats it may read; none is fine | Mail is sorted less well and 1:1s are not prepared |
| **6. Focus areas** | Two or three things you are responsible for, suggested from what TARS just read | TARS cannot tell what matters most |
| **7. What TARS cannot see** | Where do things happen that are never written down, and when may it ask? Both have a default | The usual questions and time apply |
| **8. Board and schedule** | One yes for a private page, one for running by itself. Then the first run | You ask in Claude instead |
| **9. Finish** | Your board, with a short list of what works, what you skipped and how to change it | |

### Only want to paste notes?

Do step 1 and choose to try it without tools. Paste a meeting transcript, a report excerpt,
an email thread or rough notes. TARS shows what it would remember, note and track,
and saves nothing from this first try. You can add a board (**set up my board**)
and tools later.

## Your board

The board is where most people use TARS from day to day: what needs you, who is
waiting, drafts to copy, and prepared meetings. Open the link TARS gives you and
add it to your phone's home screen. A run can take several minutes, and your
computer must be awake with Claude open.

A new board names one next step at a time, with the words to say. These are the
same steps as above. Everything the board does is in [BOARD.md](BOARD.md).

![A new board: nothing needs you yet, and one card offers to connect a calendar](images/board-first-day.png)

## When a step fails

Start with **check my TARS install** (`/doctor`). It repairs what it safely can,
tests your connections again and names the one thing to do next.

| What you see | What to do |
|---|---|
| "The local TARS helper is not connected" | Check that the TARS plugin is on, restart Claude, then `/doctor`. If it stays, check that Python is 3.10 or newer: `python3 --version` |
| TARS wants to use a folder you did not choose | Stop and name the right folder. Nothing is created before you agree |
| "Setup is incomplete" after step 1 | Say "set up TARS" again. It never overwrites what is there |
| A tool says Needs you | Read the reason next to it. Usually the sign-in ran out: reconnect the tool in Claude's connector settings, then say "test my connections" |
| A tool is refused by your company | Ask your IT team for read access. Until then, export or paste into `inbox/pending/` |
| The count TARS shows is wrong | Say so. TARS checks the account, the calendar and your time zone, then tests again |
| Claude does not see the tool at all | Turn its connector on, then start a new chat |
| An extension is written but not on | Its test has not passed. Say "connect my <tool> to TARS" to test it again |
| The board stays empty | Say "refresh my board". If a source is named as not read, fix that connection |
| The refresh button says it is waiting | Open Claude and say "refresh my board" |
| Nothing runs by itself | Say "set up my schedules". Scheduled runs need Claude open and the computer awake |
| You moved the folder | `/welcome --relocate` |

From a copy of the repository you can also run
`python3 scripts/doctor.py --workspace ~/Documents/TARS\ Workspace`.

## Your first days

| Say | What you get |
|---|---|
| "refresh my board" | The board, up to date now |
| "What should I focus on today?" | A short briefing from calendar, tasks and memory (`/briefing`) |
| "Process this meeting transcript" | Notes, follow-ups and facts worth keeping (`/meeting`) |
| "Process inbox" | Everything in `inbox/pending/`, in one go (`/maintain inbox`) |
| "What do we know about the platform rewrite?" | An answer with its sources (`/answer`) |
| "Remember that Alex owns onboarding" | A fact kept for later (`/learn`) |
| "What's pending on me?" | Everything waiting for your yes or no (`/pending`) |
| "Stress-test this plan" | Structured pushback before you commit (`/think`) |
| "What can TARS do?" | Help, and your next setup step (`/help`) |

Slash commands are optional.

## What TARS saves, and when it asks

- **Tasks that are clearly yours** are tracked without asking. You see them listed
  and can drop any of them. Anything unclear waits for your yes, and so does
  anything with money, people decisions or people outside your company. To approve
  every task, say "ask before tracking".
- **Plain facts** are saved, logged and reversible.
- **Decisions, judgments about people and facts that replace older ones** wait for
  your confirmation.
- **Nothing is sent, and nothing in your tools is changed,** without your yes for
  that action.

More in [CAPTURE.md](CAPTURE.md) and [KNOWLEDGE-MODEL.md](KNOWLEDGE-MODEL.md).

## Your workspace folder

```text
index.md             a short cheat sheet
inbox/pending/       drop files here
memory/              people, focus areas, decisions, products
journal/             meeting notes and briefings
tasks/               your tasks, unless another tool holds them
contexts/            documents and things TARS made for you
extensions/          how TARS works with your own tools
archive/             transcripts and finished material
_system/             settings and state
```

To back up TARS, copy this folder. Settings are in `_system/settings.yaml` and
explained in [SETTINGS.md](SETTINGS.md). You can also ask TARS to change one.

**Obsidian.** `/welcome --enable-obsidian` adds views over the same folder.
`/welcome --disable-obsidian` stops using them. Your notes do not move.

## Good to know

- **Office files.** `/create` uses Claude's own skills for slides, documents,
  spreadsheets and PDFs. If one is missing, you get Markdown and a hint.
- **Search.** With the optional packages, the first search by meaning downloads a
  model of about 80 MB. Without them, TARS searches by keyword.
- **Working from a repository copy.** Set `TARS_VAULT_PATH` to your workspace
  before you start Claude Code. The helper refuses to write when it cannot find a
  real workspace.

## Updating

Update the plugin and restart Claude. Then say "check my TARS install" once.
Your people, chats, settings and extensions stay as they are, and finished setup
steps are recognised. Notes from older versions stay readable.

## Read more

- [CONNECT-YOUR-TOOLS.md](CONNECT-YOUR-TOOLS.md): connecting any tool, with a full example
- [BOARD.md](BOARD.md): everything the board does
- [MOBILE-USAGE.md](MOBILE-USAGE.md): capturing from your phone
- [CATALOG.md](CATALOG.md): every workflow
- [ARCHITECTURE.md](ARCHITECTURE.md): how TARS is built
