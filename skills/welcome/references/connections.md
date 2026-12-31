# Welcome: connections, people and scope

Steps 2, 3, 5, 6 and 7 of setup, `--connect`, and the re-test `/doctor` asks
for. Outcome: every tool the owner uses is either proved with a real read, or
has a named reason and a next step. Everything here only reads the tools.

`setup_status` returns each connection's state. Say it like this:

| State | Say |
|---|---|
| `working`, `connected` | **Working**. Leave it alone: no new test, no new extension |
| `needs_you`, `broken`, `missing` | **Needs you**, with its `evidence` and the next step |
| `not_used` | **Not used** |

## Find what is there

1. Pass the tools you can see in this session to
   `refresh_integrations(session_tools=[...])`, then call `setup_status`.
2. Ask one question: "What do you use for calendar, mail, chat, tasks, meeting
   recordings and documents? Say 'none' where you don't."
3. Show one short list in the three words above. For each "none":
   `setup_status(action="skip", step="tools.<capability>")`.

With `--connect` or "TARS can't see my <tool>", skip the question and take that
one tool.

## Prove each one

A tool that is visible may still be signed out, point at another account or
refuse the call. So make one small read, show the count, and ask.

| Capability | The read | Then ask |
|---|---|---|
| `calendar` | tomorrow's events | "I can see 6 meetings tomorrow. Right?" |
| `email` | today's messages, senders and subjects only | "I can see 14 messages from today. Right?" |
| `messages` | today's messages in one chat the owner named | "I can see 9 messages in that chat today. Right?" |
| `tasks` | the owner's open tasks | "I can see 23 open tasks. Right?" |
| `meeting-recording` | recordings of the last seven days | "I can see 4 recordings this week. Right?" |
| `documents` | one document by a word in its title | "Is this the one: <title>?" |

- `resolve_capability` names the tools. When it is `ambiguous`, ask which one
  the owner means, then take the adapt route in `build-connection.md` so the
  choice sticks.
- Never open a mail body, and never call a chat search without naming a chat.
- A count of zero proves nothing. Read a day the owner knows was not empty.
- **Yes:** `setup_status(action="tested", capability, result="passed")`. A
  connection served by an extension: `validate_extension(extension_id,
  test_result="passed")`. Both keep the time and the outcome, never what was read.
- **Wrong or refused:** record `failed`, then find out why (below).
- **Nothing there to test:** go to `build-connection.md`.

## When a read fails

| What you see | Usual cause | Say |
|---|---|---|
| Sign-in or permission error | the sign-in ran out | "Open Claude's connector settings and reconnect your mail. Then say 'test it again'." |
| Refused by an administrator | company approval is missing | Name it: "Your company has to allow this. Ask your IT team for read access." Offer the hand-over route. Never look for a way around it |
| A count that is far off | another account, calendar or time zone | Ask which account or calendar, and check the `timezone` setting |
| The tool is not in the session | the connector is off, or not installed | Say where to turn it on, then ask to start a new chat |
| Right in the tool, wrong here | the tool has its own way of listing | the adapt route in `build-connection.md` |

Try once more after a fix. If it still fails, leave it as Needs you and go on
with setup: one broken tool never blocks the rest.

## Re-test

For `/doctor`, "test my connections", or after a repair: repeat the read for
each connection that is not `missing` or `not_used`, and record each result. The
count need not be confirmed again unless it is zero. A failed re-test never
switches an extension off. Name the one that broke, when it last worked
(`last_ok`), and one repair step from the table above.

## People and chats

Suggest from what was just read; the owner corrects a list instead of typing
one. Look at two weeks of calendar either side of today, and the
`people-directory` when it resolves. Then show one list and ask "What is wrong
or missing?":

| Ask about | How to suggest it | `write_setting` key |
|---|---|---|
| Manager | the directory, or a regular 1:1 with someone senior | `org.manager` |
| Direct reports | the directory | `people.direct_reports` |
| 1:1 people | recurring meetings with exactly one other person | `people.one_on_one` |
| Your own mail domains | the owner's address, and most attendees' | `org.internal_domains` |
| Chats TARS may read | chats the owner names, or picks from a list of names | `messages.scope` |

- Read each setting first (`read_setting`). When it has a value, keep it and only
  offer what is missing.
- Write only what the owner confirmed. An invitation shows that people meet,
  not who reports to whom, so never record a guess about a role.
- An empty `messages.scope` means TARS reads no chats. Say so; it is a fine choice.
  Chats an extension lists are read too, so a chat is only out when both lists
  leave it out.
- Offer people notes for the names confirmed, through `learn` and its review.

## Focus areas

Suggest two or three from the recurring meetings, tasks and subjects just read,
each with why ("three meetings and eight tasks this month"). Ask: "Which of
these are really yours, and what would finished look like?" Create the ones the
owner keeps as `skills/initiative/SKILL.md` describes. When `focus-areas`
resolves to a tool, read them there and create nothing.

## What TARS cannot see

Two short questions, each with a default the owner can accept with "fine":

1. "Where do things happen that never get written down?" Default: calls and
   hallway talks. Write the answer to `questions.outside`.
2. "When is a good time to ask you about them?" Default: the current value of
   `questions.ask_at`. Write the answer as `HH:MM`.

Say what it is for: "I ask at most a few short questions, and only when the
answer changes what I do next."
