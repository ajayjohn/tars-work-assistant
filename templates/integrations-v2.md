---
tars-config-version: "2.0"
tags:
  - tars/system
---

# Integration preferences

Optional. For a capability, list the MCP server short names you prefer, in
priority order. Leave a capability out to let TARS discover it from the tools
visible in your session. Installed extensions that declare `provides` for a
capability take precedence over this list.

Core capabilities: calendar, tasks, focus-areas, email, messages,
meeting-recording, sessions, documents, project-tracker, wiki, people-directory,
scheduler.

```yaml
capabilities:
  # calendar:   { preferred: [<server-short-name>], required: true }
  # tasks:      { preferred: [<server-short-name>] }
  # messages:   { preferred: [<server-short-name>, <fallback-server>] }

unavailable_behavior:
  required: block_workflow_with_clear_message
  optional: degrade_gracefully_and_note_gap
```

`required: true` makes TARS state the connection problem instead of quietly
skipping the step. Skills never hard-code server names; they call
`mcp__tars_vault__resolve_capability(capability=…)` and branch on its
`resolution` (resolved, unresolved, ambiguous).
