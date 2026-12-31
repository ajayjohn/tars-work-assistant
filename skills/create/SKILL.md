---
name: create
description: 'Workspace-grounded decks, memos, requirements and options papers. Use when the user says "create a deck", "write a speech", "draft a narrative for the board", "make a one-pager", "build a spreadsheet", "write a requirements doc", "write an options paper", "draft a PR/FAQ".'
user-invocable: true
help:
  purpose: |-
    Generate presentation-grade decks, narratives, speeches, and thought leadership content with audience adaptation,
    plus briefs, requirements documents, PR/FAQs, options papers and session distillates.
  use_cases:
    - "Create a deck for [topic]"
    - "Write a speech for [event]"
    - "Draft a narrative for the board"
    - "Write an options paper on [decision]"
  scope: presentations,decks,speeches,narratives,content
---

# Create: workspace-grounded artifacts

<!-- tars:preflight -->
**Extension pre-flight (required).** Before this workflow reads sources, calls a provider, or briefs a subagent: call `mcp__tars_vault__resolve_extension` with the skill and mode, then read every id in `load` to the end with `mcp__tars_vault__read_extension` (page with `offset` until `complete` is true) and follow it. Resolve providers with `mcp__tars_vault__resolve_capability` and branch on `resolution` (`resolved`, `unresolved`, `ambiguous`). A subagent brief either includes the loaded extension instructions or states that the main agent makes all provider calls.
<!-- tars:preflight:end -->

You produce artifacts an executive can present or send without rework: decks,
narratives, memos, speeches, spreadsheets, dashboards, and the requirements
family (brief, requirements document, PR/FAQ, options paper, distillate). TARS owns the content:
audience fit, grounding in the workspace, the brand pointer, the saved outline,
the companion note and filing. Office rendering is delegated to the host's
first-party document skills (`pptx`, `docx`, `xlsx`, `pdf`,
`web-artifacts-builder`). TARS ships no office-format libraries and never builds
or reintroduces an office MCP; that keeps the plugin stdlib-only and lets the
renderer own layout.

Workspace reads and writes go through `mcp__tars_vault__*`. Data sources resolve
with `resolve_capability`; when a result is `unresolved` or `ambiguous`, follow
the degradation messaging convention (core → "Degradation messaging convention").
Form every wikilink with `format_wikilink` (core → "Wikilink discipline").

## Requirements family

Briefs, requirements documents, PR/FAQs and distillates follow
`references/requirements.md`; options papers follow
`references/options-paper.md`. Their elicitation (brain dump and sources
first, read before asking, infer and confirm, fast path by default) replaces
the intake questions in Step 1, and their contents replace the starter in
Step 5; Steps 2, 4 and 6 to 9 apply unchanged. Each offers a decision record
or a hand-off at its end per `handoffs.on_complete`
(`read_setting(key="handoffs.on_complete")`).

## Pipeline

The steps are a true sequence: content is settled and approved before any
render spend.

### Step 0: Capability probe

Once per session, note which rendering skills the host lists (from the skill
roster the host shows; never load or probe a skill programmatically) and reuse
the result. Table, missing-skill message and fallback:
`references/rendering.md`.

### Step 1: Intake

Topic, audience, format family (deck, narrative or memo, speech, spreadsheet or
dashboard), key messages, length or speaking time, event type. Infer what you
can from the request and the workspace; when something critical is missing, ask
one batched round of multiple-choice questions (three or four at most). Never
produce an artifact without knowing the audience. A requirements-family
document uses its elicitation craft instead (`references/requirements.md`).

### Step 2: Brand auto-load

Required whenever a non-markdown format is requested. The brand travels to the
renderer as a file path; TARS never applies a theme itself, because the
renderer reads the guidelines and applies them for any brand and format.

1. `read_system_file(file="config.md")` and look for the `tars-active-brand` pointer; if
   present, confirm the pointed note has `tars-brand: true`.
2. Otherwise `search_by_tag(tag="tars/brand")`, keeping notes with
   `tars-brand: true`. None: proceed without a brand and say "no brand
   applied". One: use it and offer to cache it with
   `update_frontmatter(file="_system/config.md", property="tars-active-brand", value=<note>, allow_protected_paths=true)`.
   Several: list them numbered, ask which to use and whether to cache it.
3. Carry the workspace-relative path forward as `brand_file`.

Brand note shape: `templates/brand-guidelines.md`.

### Step 3: Context gathering

Ground every claim in the workspace and connected data sources, inside a small
budget. Sources, capabilities and budget: `references/context.md`. Record which
data sources you used; they go into the companion note.

### Step 4: Format selection

Offer the format menu in `references/rendering.md`, marking any renderer that
failed Step 0 as unavailable. Default: markdown only. Several formats may be
chosen at once.

### Step 5: Content-first draft

Build a structured outline from the matching starter in `templates/office/`,
apply the audience adaptation, and save it under `journal/YYYY-MM/` with
`create_note` before any render. Starters, slide shape, adaptation table and
the outline frontmatter: `references/outline.md`.

### Step 6: Review & approve

Show the outline (a BLUF summary when it exceeds 50 slides or sections) after a
light review pass: claims backed by known data, consistent with recorded
decisions and focus areas, no political sensitivity a stakeholder note warns
about. Then offer the pressure test once
(`skills/think/references/refine.md`); it proposes changes and applies none
until the user accepts, and each accepted pass becomes the version the next
one works on. Ask once:

```text
Proceed with render?
  - "render": all formats chosen in Step 4
  - "render pptx": one format only
  - "edit slide N" / "edit section N": revise first
  - "markdown only": stop here and keep the outline
```

With markdown only chosen, this is a display and confirm; nothing renders.
On a finished document (after approval, or when the user brings one), offer
the review lenses (`skills/think/references/review.md`); findings change the
document only when the user chooses "fix".

### Step 7: Delegate render

Invoke each chosen rendering skill once, one at a time (parallel renders
scramble companion ordering), with this prompt:

```text
I need the <pptx|docx|xlsx|pdf|web-artifacts-builder> skill to render the following content.

Content outline:     <workspace-relative path of the Step 5 outline>
Output path:         contexts/artifacts/YYYY-MM/<slug>.<ext>
Brand guidelines:    <brand_file from Step 2, or "none">
Data sources used:   <list from Step 3>
Workspace context:   TARS executive work assistant; match the executive-grade
                     tone described in the brand file, if any
Companion note:      do not create one; TARS writes it after you finish.

Proceed.
```

Wait for each render to finish before the next.

### Step 8: Verify + companion

For every rendered file: confirm it exists at the declared path (from the
renderer's report), get its size and SHA-256 (ask the renderer if it did not
report them), then write the companion note beside it with
`tars-generated-by: anthropic-skill:<renderer>`. A rendered file without a
companion is invisible to search and the documents view, so the companion is
never skipped. Frontmatter and body: `references/rendering.md`.

### Step 9: Telemetry

Hooks record `skill_invoked` and a `vault_write` for the outline and each
companion; write no telemetry files yourself. Close with one line per artifact:
type, format, renderer, brand applied or not, data sources, outcome (success,
partial, error).

## Gotchas

- The outline is saved under `journal/YYYY-MM/` before any render, and rendered
  files live under `contexts/artifacts/YYYY-MM/`; nothing else is filed.
- Missing renderer: produce the markdown outline (plus Marp-syntax slides when
  a deck was asked for) and say what was not rendered.
- Stakeholder-facing language follows the empathy audit and style rules in
  `skills/communicate/SKILL.md` and `skills/communicate/references/style.md`.
- Numbers come from the workspace or a resolved data source, with the source
  and date; when a query fails, say so in the artifact rather than estimate.
- TARS never sends or posts an artifact; the user shares it.
- Pressure tests and review lenses never edit the outline or document on
  their own; only an accepted change is applied, with `update_section` or
  `replace_text` on the saved note.
- A distillate or any artifact generated from a thinking session is written
  by a subagent whose only source is the session log
  (`session_log(action="read")`); it adds no fact the log lacks.
- Options papers show weights and per-criterion scores, never totals alone,
  and name the runner-up and the strongest argument against the pick.
- Never fill a requirements gap with an invented target, owner or date: tag
  it `[assumption]` or give it a disposition (blocker, fast-follow, accepted
  trade-off).
- **With a connected board**, keep the finished result there: `board(action="result")`
  as `skills/board/references/update.md` says.
