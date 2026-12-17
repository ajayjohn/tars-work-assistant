# Next steps: workflow catalog

Load this for help, for "what next", and at any checkpoint where a skill hands
off. The outcome is one recommended next step, grounded in what already exists
in the workspace for the topic, with the reason in a sentence. A default, not
a menu: name one step; mention a second only when the evidence is genuinely
split.

## The main chain

For a decision that is still open, steps usually run in this order:

discovery → diverge → converge (to about three) → pressure test each →
options paper → the room → decision record → communicate.

Skip what the evidence already covers: a topic arriving with three worked
options starts at the pressure test, not at discovery. Requirements documents,
course corrections and retrospectives join the chain as the catalog shows.

## Catalog

| Step | Where it runs | Preceded by | Followed by | Output and where it lands |
|---|---|---|---|---|
| Discovery | `think` discovery | a vague problem, "help me think" | diverge, or analysis when the question is already sharp | discovery questions and a framed problem; session log (kind `analysis`) |
| Diverge | `ideate` (generation) | discovery | converge | ideas in `contexts/ideation/<slug>/`, session log (kind `ideation`) |
| Converge | `ideate` converge | diverge | pressure test | a short list, normally three, with the convergence move named; same log |
| Pressure test | `think` refine | any draft, plan, short list or recommendation | whatever produced the draft, now accepted | accepted changes to the draft; session log (kind `refine`) |
| Options paper | `create` options paper | converge, pressure test | the room, or decision record | `contexts/artifacts/YYYY-MM/`; session log (kind `options`) |
| The room | `think` room | options paper, or a contested proposal | decision record, forge | discussion synthesis on request; session log (kind `room`) |
| Forge | `think` forge | an idea the owner is tempted by | decision record (hardened), a new discovery (clearer), nothing (killed) | session log (kind `forge`) with its exit |
| Decision record | the skill where the decision was made (confirm-tier) | pressure test offered; options paper, room, forge or correction | communicate | `memory/decisions/` (`tars/decision`) |
| Communicate | `communicate` | decision record, correction | none, or a pressure test on the draft | a draft in the conversation; sending is the owner's |
| Requirements documents (brief, requirements document, PR/FAQ, distillate) | `create`, drafted with `think` | a decision, a hardened forge, a converged idea | pressure test, then review lenses (`think` review) | `contexts/artifacts/YYYY-MM/`; session log (kind `requirements`) |
| Focus-area plan | `initiative` planning | a decision to do the work | pressure test | the focus-area note |
| Correct course | `initiative` correct course | an evidenced trigger in a status check | decision record, communicate | focus-area changes, session log (kind `correct-course`) |
| Retrospective | `initiative` retrospective | a focus area closing | lessons to `learn`; the next focus-area plan | `journal/YYYY-MM/…-retrospective.md`, session log (kind `retrospective`) |

## Reading what exists

For the topic at hand, gather evidence before recommending:

1. Open sessions: `session_log(action="list", status="open")`. An open log on
   the topic comes first: recommend resuming it from the log.
2. Closed logs and their outcome: `session_log(action="read", log)` on the
   topic's logs found with `fts_search` in `journal/`.
3. Outputs: decisions (`search_by_tag(tag="tars/decision", query=<topic>)`
   and their `tars-status`), artifacts and ideation folders (`fts_search`),
   the focus-area note.

An output file is evidence that a step **started**, not that it finished. A
step counts as finished only when its session log is closed with an outcome
(`hardened`, `killed`, `clearer`, `complete`), when a decision record is
`decided` or later, or when the owner says so. An abandoned log means the step
did not finish: say so and ask whether it still matters, rather than
recommending the step after it.

Then recommend the step that follows the last finished one, skipping steps
whose output already exists and is finished. A `killed` forge ends the chain
for that idea: recommend nothing further for it.

## At a checkpoint

When a step finishes and the next one is known, read `handoffs.on_complete`
(`read_setting`) once per session:

- `offer` (default): name the next step and why, and wait.
- `continue`: go straight into it, saying which step started.
- `stop`: end, naming the next step so the owner can pick it up later.

Pause only at the end of a phase, never for a menu after every step. The
pressure test is always offered, never run unasked, before a decision record
is written. Unattended runs never continue into a step that needs the owner;
they stage it as a queue question (core → "Unattended runs").
