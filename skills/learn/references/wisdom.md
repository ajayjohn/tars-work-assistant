# Wisdom

For learning content: articles, podcasts, books, videos, papers, talks. Use it
when the owner is learning, not collaborating; meetings go to the meeting
skill. The outcome is one wisdom record in `journal/` that stands on its own
for a reader months later, plus any durable memory and follow-ups it
justifies.

## Source and directive

State the source type and which directive applies.

- **A, conversational (default):** podcasts, interviews, panels, talks, blog
  posts, newsletters, threads. Extract reframing statements, novel
  perspectives, mental models, specific non-obvious advice, and memorable
  quotes.
- **B, authoritative:** papers, technical guides, textbooks, standards,
  specifications, course material. Extract core concepts, methods in plain
  language, key findings and their implications, definitions, and reference
  frameworks.

A mixed source (a podcast with a researcher) uses A, with B's rigour on the
technical parts. Resolve person names with `resolve_alias` first, or mark
them unknown.

## Self-contained insights

Each insight carries its context, argument, implication and reference
(timestamp or section). A bare label fails the reader:

- Weak: "Bicycle for the mind: the speaker said AI is a bicycle for the
  mind. (22:15)"
- Strong: "**AI as amplification, not replacement.** The speaker rejected the
  replacement narrative: like the bicycle for walking, AI multiplies what one
  person can do in a narrow domain, which moves the question from human
  versus machine to human with machine. (22:15 to 23:45)"

## Record

`create_note(template="wisdom-journal",
path="journal/YYYY-MM/YYYY-MM-DD-wisdom-<topic-slug>.md")` with `tars-date`,
`tars-source-type`, `tars-source-title`, `tars-author` and `tars-topics`. The
`wisdom-` prefix keeps these apart from meeting records. Body, under the
template headings: source analysis (type, author, topics, directive);
numbered insights; key quotes with attribution; implications for current
work, linked with `format_wikilink`; sections worth reviewing directly in the
source; follow-up actions.

## Memory and follow-ups

Run each insight through the durability tests. Insights that pass and are
`NEW` or `UPDATE` against existing memory (`search_by_tag`, `fts_search`) go
through the memory flow in `memory.md`, one numbered review. Insights that fail
stay in the wisdom record only.

Follow-up actions that pass the task tests (concrete, one owner, verifiable)
are staged with `proposals(action="stage", items)`; vague ones ("think more
about this") are listed as filtered out.

## Reply

Source analysis, the insights, key quotes, implications, recommended direct
review, then the record path, a memory-updates table (as in `memory.md`), and
the proposals staged.
