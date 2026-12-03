# Calibrate

A short conversation that leaves two files every unattended run reads:
`_system/user-model.md` (who the owner is and how they work) and
`_system/working-agreement.md` (what TARS may do without asking). Run it on
request, after setup, and when the weekly understanding check finds the model
out of date.

## Before asking anything

Read what is already known: `read_system_file` for both files and
`_system/settings.yaml`, the owner's people note, recent briefings, the
telemetry-observed fields in the user model, and `proposals(action="list",
status="all")` for what the owner promoted or dismissed. Infer first; ask only
about what the workspace cannot tell you.

## Conversation

One question per message, each with your current best guess for the owner to
confirm or correct. Cover, in this order, and stop as soon as you have enough:

1. Role, the outcomes they are measured on, and who they answer to.
2. The people and sources that matter most (signals for the sweep's relevance).
3. Working rhythm: when briefings help, how much detail, which days are heavy.
4. What TARS may write silently, what it must confirm, what it must never touch.
   Offer the default tiers and ask only which classes to move.
5. Topics or people that are sensitive.

## Output

Draft both files and show them in full. Write only after the owner agrees:
`write_profile(kind="user-model", content, approved=true)` and
`write_profile(kind="working-agreement", content, approved=true)`.

User model body: role and outcomes; key people and why; sources by importance;
rhythm and preferences; sensitive areas. Plain statements, no speculation.

Working agreement body, with these headings so unattended runs can follow it:

```markdown
## Silent
- <class of change TARS may write and log without asking>

## Confirm
- <class of change that waits for a numbered review>

## Never
- <what TARS must not write or do>

## Notes
- <anything else about how to work together>
```

Classes move between Silent and Confirm only; the guardrail block list stays in
Never. A later calibrate replaces the body; the previous version is backed up.
