# Initiative: planning mode

Plan a focus area from a product-management perspective: its outcome, finish
line, plan and people, plus the business case and feasibility. The owner should
be able to take the plan into a staffing or prioritisation conversation.

Planning is qualitative. Never give hour or sprint estimates and never create
tickets; dependency analysis is never skipped, because missed dependencies are
the usual reason a plan fails.

## What the plan covers

**Skill sets.** Competencies needed (technical, domain, operational), each with
the proficiency level (basic, intermediate, expert) and coverage (covered,
partial, gap).

**Milestones.** Outcome-oriented, not tasks, with a timeline range:

| Phase | Example |
|---|---|
| Discovery | "User research complete with pain points validated" |
| Design | "Technical architecture approved" |
| Build | "MVP deployed to staging" |
| Launch | "Soft launch with beta customers" |
| Scale | "GA release with target adoption" |

**Dependencies, risks, assumptions.** Internal teams, vendors and data sources;
technical, resource, timeline and market risks; what must be true for success.

**Complexity and effort.**

| Dimension | Low | Medium | High |
|---|---|---|---|
| Technical | known patterns | some unknowns | novel |
| Coordination | single team | 2 or 3 teams | org-wide |
| Timeline | flexible | target date | hard deadline |

Effort profile: light, medium, heavy or major. Door type: one-way
(irreversible) or two-way (reversible).

## Context

Read the focus-area note (or provider record) and up to 3 related notes, run up
to 3 `project-tracker` queries when it resolves, and up to 2 journal entries
from the current month. Initiatives the work belongs to are background context
only.

## Output

```markdown
## Focus area plan: [Name]

### Executive summary
[2-3 sentences: outcome, finish line, why now]

### Skill sets required
| Skill | Level | Coverage |
|-------|-------|----------|

### Milestones
1. **[Phase]:** [Outcome] (timeline range)

### Dependencies
- Internal: [team or person link]
- External: [vendor link]

### Risks and assumptions
| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|

### Effort profile
- Technical complexity: [L/M/H]
- Coordination: [L/M/H]
- Overall: [Light/Medium/Heavy/Major]
- Door type: [One-way / Two-way]
```

## After the plan

Checkpoint: offer the pressure test on the plan
(`skills/think/references/refine.md`) before anything is recorded. A plan is
cheapest to change before people commit to it, and each accepted change
produces the version that gets recorded.

Then offer to record the outcome, finish line and plan in the focus-area note
(the provider, or `memory/focus-areas/` from `templates/focus-area.md`), and
write only what the owner approves. Choices the plan settles (scope, door
type, a vendor) are decisions: offer the decision record as
`correct-course.md` describes, confirm-tier.
