# Board: what other workflows do

Only when `board(action="status")` says a page is connected. Inside a full board
refresh skip this: that run updates the page.

## Keep the result

So the owner finds it again on the TARS page:

```text
board(action="result", kind="meeting|briefing|create|initiative|maintain|answer",
      title="Supplier call, first round", line="Two suppliers left. Samples arrive next week.",
      person?, area?, item?, run_link?)
```

One per piece of work, when it is finished and saved. `line` says what came of it, not
what you did. For `answer` only when the owner asked something they may look up
again; a quick lookup leaves no trace. Nothing private about another person that the
owner did not ask for.

## Short update

At the end of a sweep, a prepared briefing, a processed meeting or an answered
`/pending`, and for "apply my board taps":

1. Read `taps`. If there are any: `board(action="begin", mode="taps")`, `apply`, and work
   through the routes (`routes.md`), then finish as `refresh.md`, "Finish".
   `started: false`: another run is doing it.
2. With no taps: `board(action="build")`. When `files` is only `board/meta`, stop:
   nothing changed. Otherwise write, then `published` (`refresh.md`, "Writing to the
   page").

It reads no other source.
