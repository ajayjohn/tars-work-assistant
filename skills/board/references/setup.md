# Board: setup

Takes about two minutes. One question to the owner, then no more.

## 1. Say what it is and ask

> "I can keep a private page for you: your day, who is waiting on you, what you
> promised, and drafts ready to send. It works on your phone too.
>
> What goes on it: names, short summaries and quotes from your calendar, mail,
> messages and notes. It is stored in your own Claude account, only you can open
> it, and you can delete it at any time. Your workspace files stay on this
> computer.
>
> Shall I set it up?"

Continue only on a yes. On a no, do not ask again unless the owner brings it up.

## 2. Create the page

1. `board(action="status")` returns `page_file`. Publish that file as
   `index.html` of a new page, unchanged, titled "My day board", icon "sun".
2. Declare its database with one rule, so nobody but the owner can read or
   write it even if the page is shared by accident:
   `{"db": {"rules": [{"path": "", "read": "admin", "write": "admin"}]}}`.
3. `board(action="connect", slug, url, page_published=true)`.

## 3. Let the refresh button start the jobs (optional)

Without this, the button leaves a request that the next run picks up, and shows
the owner the words to start it now. With it, the page starts the jobs itself.
Offer it only when all of these hold:

- the page can call the connection that `resolve_capability("scheduler")`
  names, and that connection has a tool to run a job now;
- the owner has a `board-refresh` job (below) registered there.

Then add the connection and that one tool to the page's declaration (keep the
database rule), and call
`board(action="connect", trigger={server, tool, args: [<the input that starts the board-refresh job>]})`.
Tell the owner that the page asks for permission the first time they tap
Refresh. If starting does not work, `connect` with `trigger=null`.

## 4. Fill it

Run `references/refresh.md` once, attended. In a new workspace most of it is
empty, and the page names the one next step itself. Do not invent items to make
it look full.

## 5. Keep it filled

Offer one schedule, in plain words: "I can have it ready before your day starts
and refresh it at midday. It uses some of your Claude usage each time, and your
computer has to be awake with Claude open." On a yes, add `board-refresh` to the
`schedule` setting (for example `"45 7,12 * * 1-5"`) and follow
`skills/welcome/references/schedules.md`. The job covers the sweep, the
briefing draft and the board, so leave out or remove separate `sweep` and
`briefing-prepare` jobs at the same times, after saying so.

## 6. Hand it over

> "Your board is ready: {url}. Open it on your phone and add it to your home
> screen. Tap the circle when something is done. To change anything, tell me
> here or in the box at the bottom of the page."

## New version

When `status` says `page_update: true`, publish `page_file` to the same page
(its slug, its live version as the base, everything else kept) and call
`board(action="connect", slug, page_published=true)`. The data stays. This
needs no question: the owner agreed to the page, and it still shows only their data to them.
