# TARS slash commands

Slash commands are shortcuts, not requirements. TARS routes natural-language
requests to the same skills.

Each slash command in `commands/` is a thin wrapper around a skill under
the repo's `skills/` tree. The wrapper's sole job is to point Claude Code
at the skill's `SKILL.md`; all pipeline logic lives in the skill. Commands
that run workflow skills must also name the generic extension pre-flight so
direct slash-command execution cannot bypass workspace-installed extensions.

## Mapping

| Command | Skill | Purpose | Natural-language example |
|---------|-------|---------|--------------------------|
| `/help` | [skills/core/](../skills/core/SKILL.md) | Command and workflow help | "What can TARS do?" |
| `/answer` | [skills/answer/](../skills/answer/SKILL.md) | Fast lookup with full-text + semantic fallback | "What do we know about the platform rewrite?" |
| `/board` | [skills/board/](../skills/board/SKILL.md) | Your private day board: set up, open, refresh, apply your taps | "Refresh my board", "open my board", "apply my board taps", "rebuild my board" |
| `/briefing` | [skills/briefing/](../skills/briefing/SKILL.md) | Adaptive daily / weekly / re-entry briefing | "What should I focus on today?" |
| `/communicate` | [skills/communicate/](../skills/communicate/SKILL.md) | Stakeholder drafting with RASCI | "Draft a follow-up to Sam from this call" |
| `/create` | [skills/create/](../skills/create/SKILL.md) | Decks, documents, and the requirements family (brief, requirements document, PR/FAQ, options paper, distillate) | "Write an options paper for the EU entry" |
| `/doctor` | [skills/doctor/](../skills/doctor/SKILL.md) | Install, workspace and connection check | "Check my TARS install" |
| `/ideate` | [skills/ideate/](../skills/ideate/SKILL.md) | Ideation: techniques by catalog, diverge then converge | "I need surprising angles for positioning this feature" |
| `/initiative` | [skills/initiative/](../skills/initiative/SKILL.md) | Focus-area plan, status, course correction, retrospective, performance | "Where are we on the onboarding focus area?" |
| `/learn` | [skills/learn/](../skills/learn/SKILL.md) | Memory save or wisdom extraction | "Remember Sarah owns onboarding" |
| `/lint` | [skills/lint/](../skills/lint/SKILL.md) | Workspace lint — deterministic + LLM checks | "Check the workspace for stale or broken items" |
| `/maintain` | [skills/maintain/](../skills/maintain/SKILL.md) | Inbox / sync / archive sweep | "Process everything in my inbox" |
| `/pending` | [skills/core/](../skills/core/references/pending.md) | The owner queue: everything waiting on you, answered in one reply | "What's pending on me?" |
| `/meeting` | [skills/meeting/](../skills/meeting/SKILL.md) | Meeting transcript pipeline | "Process this meeting transcript" |
| `/tasks` | [skills/tasks/](../skills/tasks/SKILL.md) | Task extraction / manage | "Extract the action items from this" |
| `/think` | [skills/think/](../skills/think/SKILL.md) | Analysis, pressure test, room, forge, review lenses | "Stress-test this roadmap decision" |
| `/welcome` | [skills/welcome/](../skills/welcome/SKILL.md) | Setup, connecting tools, continued setup | "Connect my calendar to TARS" |

## Why wrappers remain

Retiring these wrappers in favor of the host's
skill auto-registration is possible (`user-invocable: true` in skill frontmatter).
It is deferred until auto-registration can be verified
end-to-end on a fresh install — the wrappers are small, stable, and
guarantee slash-command availability today.

## Adding a new command

1. Add a new skill folder under `skills/` containing a `SKILL.md`.
2. Add a matching wrapper file in `commands/` (3 lines of body, following
   the pattern of the existing wrappers in `commands/`).
3. Include the standard extension pre-flight line before the skill handoff:
   `list_extensions` → `resolve_extension` → `read_extension` for matches →
   resolve declared capabilities.
4. Update the mapping table above.

## Adding an extension instead

Most third-party tool behavior should not become a new command. Provider
adapters, workflow playbooks, template packs, retrieval packs, and validation
packs belong in workspace extensions under `extensions/`, registered through
`_system/extensions.yaml`. Core commands such as `/maintain`, `/meeting`,
`/create`, `/answer`, `/briefing`, and `/lint` stay responsible for routing,
review gates, and persistence.

Use a command only when TARS needs a new top-level workflow. Use an extension
when an existing workflow needs provider-specific or domain-specific guidance.
