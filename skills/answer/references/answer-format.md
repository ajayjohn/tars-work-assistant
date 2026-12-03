# Answer format

Load when composing anything beyond a one-line answer: the layout, citation
labels, and the responses for gaps, partial answers and a new workspace.

## Layout

```markdown
**<Direct answer in one sentence, with the date it holds as of.>**

<Only the supporting detail the question needs.>

Sources:
- [[<note name returned by retrieval>]] (person note, confirmed 2026-03-02)
- Calendar: 2026-03-21 "Platform Review", 14:00
- Email: "Re: renewal terms", 2026-03-18, <link>
Not checked: wiki (not connected); messages (budget spent).
```

Keep the "Not checked" line whenever a plausible source was skipped. Omit it
only when every relevant source was searched.

Examples of the bottom line:

- "**You last met Alex Example on 2026-03-21** at the Platform Review."
- "**Decision: REST over GraphQL for the public API**, made on 2026-03-19
  by [[Alex Example]] and [[Sam Example]]."
- "**The renewal is in legal review** (tracker, updated 2026-11-28). As of
  2026-10-02 the plan was to sign in October; that date has passed."

## Citation labels

| Source | Cite as | Label |
|---|---|---|
| Living note | `[[Note name]]`, with `tars-last-confirmed` when it matters | none |
| Record (journal, decision, meeting) | `[[Note name]]` plus its date | none |
| Semantic hit | `[[Note name]]#chunk-N` | none |
| Transcript | `[[Note name]]` | "verbatim" |
| Calendar | `Calendar: YYYY-MM-DD "<event>"` | none |
| Tasks provider | `Tasks: <list> — <task>` | none |
| Connected source | `<Capability>: "<title>", YYYY-MM-DD, <link>` | none |
| Web | `Web: <URL>` | "From web search" |
| No source | `Note: general knowledge, not from your workspace` | low confidence |

Use the note names retrieval returns; call `format_wikilink` before linking a
name you typed yourself.

## Nothing found

```markdown
**I could not find this in your workspace or connected sources.**

Checked: memory, meeting journals, transcripts, email (3 searches).
Not checked: wiki (not connected).
Next: if you know roughly when it was discussed, I can check that week's
transcripts; or I can search the web if this is an external question.
```

Never fill the gap with a plausible guess.

## Partial answers

```markdown
**Partial answer:** <what is known, with sources and dates>.

**Unknown:** <the specific detail>. Checked: <sources>. It was not captured.
```

## New workspace

When every workspace source returns nothing and the workspace looks new
(`read_setting(key="user.name")` is empty, or `memory/` holds fewer than three
entity notes), and the question was about the user's own work:

```markdown
Your workspace is new, so I don't have stored context yet.

Three quick ways to seed it:
1. Paste a meeting transcript and run `/meeting`.
2. Tell me a fact to remember: `/learn Sam Example is the new VP Engineering`.
3. Run `/briefing` to see what's set up so far.

If this folder still needs setup, run `/welcome` first.
```

Skip this block for external or general-knowledge questions.
