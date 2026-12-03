# Create: the content-first outline (Step 5)

The outline is the artifact's content. It is saved and reviewed before any
render, so a wrong message costs a minute of editing rather than a re-render.

## Starters

Starters live in `templates/office/` and use `{{placeholder}}` fields.

| Template | Shape |
|---|---|
| `deck-executive.md` | Title, executive summary, 5 to 10 content slides, appendix |
| `deck-narrative.md` | Six-page narrative memo |
| `deck-technical-review.md` | Background, options, recommendation, open questions |
| `spreadsheet-kpi-dashboard.md` | Sheets, columns, sample rows |
| `spreadsheet-roadmap.md` | Swimlane grid of focus areas or initiatives over time |
| `doc-decision-memo.md` | BLUF, context, options, recommendation |
| `doc-project-status.md` | Milestones, risks, asks |
| `html-board-update.md` | Single-page narrative with charts |

Speeches use the narrative starter with speaking-time sections.

## Section shape

```markdown
## Slide 1: Title
**Key points:** ...
**Speaker notes:** ...
**Suggested visual:** ...
```

## Audience adaptation

| Audience | Adaptation |
|---|---|
| Upstream (board, executives) | BLUF, ROI and risk, concise, strategic framing |
| Downstream (team) | Context-rich, motivating, explicit RASCI |
| External (conference, partners) | Thought leadership, industry framing, no internal jargon |

Stakeholder language passes the empathy audit and style rules in
`skills/communicate/SKILL.md` and `skills/communicate/references/style.md`.

## Saving the outline

```text
mcp__tars_vault__create_note(
  path="journal/YYYY-MM/YYYY-MM-DD-<slug>.md",
  name="YYYY-MM-DD <Artifact Title>",
  frontmatter={
    "tags": ["tars/journal"],
    "tars-date": "YYYY-MM-DD",
    "tars-title": "<title>",
    "tars-type": "deck | narrative | speech | spreadsheet | brief | requirements | prfaq | options-paper | distillate",
    "tars-audience": "Board | Conference | Team | <stakeholder>",
    "tars-topic": "<primary topic>",
    "tars-initiatives": ["<wikilink from format_wikilink>"],
    "tars-output-formats": ["markdown", "pptx"],
    "tars-brand-applied": "<brand note name or 'none'>",
    "tars-created": "YYYY-MM-DD"
  },
  body=<outline markdown>
)
```

Revisions after review update the same note (`update_section` or
`replace_text`), not a second copy.
