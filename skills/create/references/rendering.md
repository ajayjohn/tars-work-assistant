# Create: renderers, format menu and companion notes

Used by Steps 0, 4 and 8 of the create pipeline. TARS never renders office
formats itself; it hands a saved outline and a brand path to a first-party
document skill and files the result.

## Renderers (Step 0)

Read the host's skill roster once per session and reuse the result.

| Skill | Output | Needed when |
|---|---|---|
| `pptx` | `.pptx` | a deck beyond Marp markdown |
| `docx` | `.docx` | Word output |
| `xlsx` | `.xlsx` | a spreadsheet |
| `pdf` | `.pdf` | PDF output |
| `web-artifacts-builder` | HTML | a browser-renderable page or presentation |

When a requested renderer is missing, say once:

> "The `<skill>` document skill isn't available in this Claude Code install.
> Install it (it usually comes bundled) or I can produce markdown or Marp
> output for now."

Fallback: the markdown outline, plus Marp-syntax slides when a deck was asked
for, with the gap named in the reply.

## Format menu (Step 4)

```text
Target output (pick one or more, e.g. "1+2"):
  1. Markdown only (always available, fastest)
  2. PowerPoint deck (.pptx)          [pptx skill]
  3. Word document (.docx)            [docx skill]
  4. Excel workbook (.xlsx)           [xlsx skill]
  5. PDF (.pdf)                       [pdf skill]
  6. HTML presentation                [web-artifacts-builder skill]
  7. Marp-syntax markdown slides      [always available; user renders locally]
```

Mark any option whose renderer is missing as unavailable. Default: 1.

## Companion note (Step 8)

One companion per rendered file, written after the render finishes, beside the
file. It makes the binary searchable and lists it in the documents view.

```text
mcp__tars_vault__create_note(
  path="contexts/artifacts/YYYY-MM/<slug>.md",
  name="<slug>.<ext>",
  frontmatter={
    "tags": ["tars/companion"],
    "tars-companion-of": "<slug>.<ext>",
    "tars-original-file": "<slug>.<ext>",
    "tars-original-type": "pptx | docx | xlsx | pdf | html",
    "tars-generated-by": "anthropic-skill:<pptx|docx|xlsx|pdf|web-artifacts-builder>",
    "tars-orchestrated-by": "tars-create",
    "tars-generated-at": "<ISO 8601>",
    "tars-brand-applied": "<brand note name or 'none'>",
    "tars-source-initiative": "<wikilink from format_wikilink>",
    "tars-source-data": [
      {"capability": "<capability>", "server": "<resolved>", "query": "<query or path>"}
    ],
    "tars-file-size": "<bytes>",
    "tars-sha256": "<hex>",
    "tars-created": "YYYY-MM-DD",
    "tars-modified": "YYYY-MM-DD",
    "tars-summary": "<one paragraph on what the artifact contains>"
  },
  body=<structure summary: slide, section or sheet list>
)
```

`tars-original-type` accepts `pdf`, `docx`, `xlsx`, `pptx`, `html` (schema
enum). Omit `tars-source-initiative` and `tars-source-data` when they do not
apply rather than writing empty values.
