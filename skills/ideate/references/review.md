# Collision: executive review, review mode and deepen shortcut

## Presenting a session

Show every curated idea, best aggregate score first within each bucket. Log
each shown idea as an `idea` entry (`[N] <first sentence> (score X.X)`)
before presenting, so the review survives compaction.

Open with a one-sentence BLUF about what the session revealed, not what it
produced: find the common structural pattern, or the single most surprising
insight, in the top 2 or 3 collision ideas. For example: "The most
non-obvious angle this session surfaced: [mechanism] challenges the
assumption that [assumption in the brief]." Do not ask the user to confirm
it, and never open with "Here are your ideas."

```
**[BLUF: the most striking structural insight from this session]**

### Collision ideas
*(The domain mechanism is structurally embedded; the insight needs the collision.)*

**[1]** [2-4 assertive sentences in the user's vocabulary.]
Source: [Domain] — [the mechanism in one plain sentence, no jargon]
Objection: [the strongest real counterargument, not softened]
Score: [X.X/5]
Next step: [verb + deliverable + timing + owner]

### Insights without collision
*(Strong ideas from the process; the domain is supplementary, not structural.)*

**[1]** [Idea]
Objection: [...]
Score: [X.X/5]
Next step: [...]

### Domains used
[Family names, one line each]

**Flag your reactions** (reply with idea numbers):
- `love [N,N]`: directionally right, develop it (saved as a priority idea)
- `like [N,N]`: interesting, save for later (saved as a candidate)
- `skip` or `done`: session logged, no ideas saved
- `more about [N]`: expand this idea
- `another round`: follow-up session with deepen and refresh
- `save all`: save everything as liked

Combine freely: "love 2, like 1 4, skip 3 5 6".
```

### More about [N]

Trace the mechanism through the reference text that produced it, state what
would have to be true for the idea to work, name 2 or 3 falsifying
conditions, and suggest a cheap test of the core claim before committing
resources. Generate no new ideas while expanding.

Once flags arrive, log them as one `decision` entry ("love 2; like 1, 4;
skip 3, 5, 6") and go to `capture.md`. The flags are this technique's
convergence; offer the hand-off in `converge.md` → "Hand-off" for the loved
ideas.

## Review mode

For "show my past ideas for X":

1. `search_by_tag(tag="tars/ideation-project", query=<subject>, limit=5)` and
   read the best match for its path.
2. `search_by_tag(tag="tars/ideation-idea", query=<subject>, limit=50)`, kept
   to ideas whose `tars-project` points at that project.

Group by project and session:

```
## Ideation ideas: [subject]

### [Project] — [N] sessions, [M] loved, [K] liked

Session [N] ([YYYY-MM-DD]), [mode], [domains]:
  ★ [loved idea, first sentence]  (score X.X | next step: ...)
  ○ [liked idea, first sentence]  (score X.X)

[[session note]] | [[project note]]
```

If nothing is saved: "No ideation ideas saved for this topic yet. Start a
session?"

## Deepen shortcut

For "more ideas like the ones I loved":

1. Find the project: match the slug if given, otherwise
   `search_by_tag(tag="tars/ideation-project", limit=5)` sorted by
   `tars-last-session`, newest first. If several fit, offer the top 3.
2. Read the project note: domain families, forbidden topics, session count.
3. Load the loved ideas (`search_by_tag(tag="tars/ideation-idea",
   query=<slug>, limit=20)`, `tars-flag: loved`).
4. Confirm: "Continuing [[project]], session N+1. K loved ideas so far. Deepen
   will explore new sub-specialties in [families with loved ideas]; refresh
   will find disciplines with the same mechanism. [Confirm / Change mode]"
5. Reuse the project brief (no brief construction) and run domain generation
   with deepen + refresh (`domains.md`).
