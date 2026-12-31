<!-- Copyright 2026 Ajay John. Licensed under PolyForm Noncommercial 1.0.0. See LICENSE. -->

# TARS

An assistant for people whose work is other people: meetings, promises, follow-ups
and decisions. TARS is a plugin for Claude. It reads the tools you connect, keeps
what matters as plain files on your computer, and shows you one page a day with what
needs you. It drafts. You decide and send.

![The day board early in the morning: a landscape at sunrise shows the day's meetings, and a short list shows six things that need you](docs/images/board-morning.png)

*Every person, company and message in these pictures is invented.*

## One day with TARS

**Morning.** You open your board. It has read the calendar, mail and messages, and
says what the day looks like. **Needs you** holds seven things at most, each with the
reason it is there. Go through them one at a time, or tap several away together.

<img src="docs/images/board-item-phone.png" alt="On a phone: one open item with its story, the exact words of the request and a draft reply" width="250" align="right">

**Between meetings.** Open an item on your phone for the story, the original message
and a draft. Copy it, change it, send it. Ask a question right there ("What did Ines
say last week?") and the answer appears on the item.

**Before a 1:1.** What you owe them, what they owe you and what to raise, on a page
you can share. Afterwards, type or dictate a few lines. TARS turns them into notes
and follow-ups, and asks before it adds any.

**Evening.** TARS asks about the few things it cannot see, such as a call that left
no notes. Answering is optional, and it tells you what it assumes if you don't.

<br clear="right">

## What else it does

- **Remembers.** People, decisions, commitments and focus areas, each with its source
  and date. Ask "what do we know about…" at any time.
- **Processes meetings.** Paste a transcript or rough notes, get the record, the
  decisions and the follow-ups.
- **Thinks with you.** Stress-test a plan, argue it from several sides, write the
  options paper.
- **Prepares documents.** Decks, memos, requirements and updates, based on what your
  workspace already knows.

The full list is in [docs/CATALOG.md](docs/CATALOG.md).

## Start

1. Install the plugin from its marketplace in Claude, or from a local copy
   ([docs/GETTING-STARTED.md](docs/GETTING-STARTED.md)).
2. Say **set up TARS** (or `/welcome`). It takes a few minutes, and you can stop and
   continue later.
3. Say **set up my board**, open the link, and add it to your phone's home screen.

TARS works without any connection: paste things in. With a calendar and mail
connected it does most of the work itself. If your tool has no ready connection,
TARS helps you build one: [docs/CONNECT-YOUR-TOOLS.md](docs/CONNECT-YOUR-TOOLS.md).

You need the Claude desktop app for scheduled runs, and Python 3.10 or later. Your
computer has to be awake with Claude open while TARS runs.

## Privacy and control

- Your workspace is a folder of Markdown files on your computer. No other database, no
  account with us, nothing sent to the maker of the plugin.
- What TARS reads goes to Claude, like anything else you give Claude. The board is
  stored in your own Claude account and only you can open it.
- TARS never sends a message, spends money or changes another tool on its own. A tap
  that closes a linked task closes that one task.
- Clear tasks and plain facts are saved without asking, logged, and can be undone.
  Decisions, corrections and judgements about people wait for your yes.
- Card numbers, tax numbers and keys are blocked before anything is written.

## Read more

| For | Read |
|---|---|
| Installing and the first hour | [GETTING-STARTED](docs/GETTING-STARTED.md) |
| The board | [BOARD](docs/BOARD.md) |
| Connecting calendar, mail, chats and tasks | [CONNECT-YOUR-TOOLS](docs/CONNECT-YOUR-TOOLS.md) |
| Every command, with what to say | [COMMANDS](docs/COMMANDS.md) |
| What you can change | [SETTINGS](docs/SETTINGS.md) |
| Phones and capturing on the go | [MOBILE-USAGE](docs/MOBILE-USAGE.md) |
| Everything TARS does | [CATALOG](docs/CATALOG.md) |
| How it reads, stages and asks | [CAPTURE](docs/CAPTURE.md) |
| How memory works | [KNOWLEDGE-MODEL](docs/KNOWLEDGE-MODEL.md) |
| Writing extensions | [EXTENSIONS](docs/EXTENSIONS.md) |
| Which apps can run it | [HOSTS](docs/HOSTS.md) |
| How it is built | [ARCHITECTURE](docs/ARCHITECTURE.md), [BUILD](docs/BUILD.md), [CONTRIBUTING](CONTRIBUTING.md) |
| What changed | [CHANGELOG](CHANGELOG.md) |

Questions and problems: open an issue on GitHub.

## License

This repository is licensed under PolyForm Noncommercial 1.0.0. See [LICENSE](LICENSE).
