# Deep analysis

A full chain: strategic analysis, then validation and one round of room
voices in parallel, then one hardened synthesis. Use it when the user asks
for a deep dive or the decision is high-stakes enough to justify the cost.
Unlike the room (`room.md`), the user does not steer the voices here; deep
analysis delivers a recommendation, and the user can take any open conflict
into the room afterwards.

## Chain

1. **Log.** `session_log(action="start", topic=<topic>, skill="think",
   kind="analysis")`. Append the analysis's key findings, each returned
   critique's weakest point and each voice's claim, and the final
   recommendation.
2. **Strategic analysis** in the main agent, following `analyze.md` in full
   (it shares this log).
3. **Validation and voices** as subagents launched in one message so they
   run concurrently: one validation subagent, and one subagent per voice
   (two or three voices whose incentives collide on this decision, cast as
   in `room.md`: roles from `read_setting(key="thinking.personas")`, each
   with an incentive and a behaviour; a simulated stakeholder only with the
   cited evidence and the "(simulated)" label). Each receives the complete
   strategic analysis text inside its brief (not a workspace file: the
   workspace keeps records, not scratch) and works in isolated context, so
   no voice anchors on another. None writes to the workspace.
4. **Final synthesis** in the main agent from the analysis and the returned
   objects. Close the log with outcome `complete`.

If a subagent fails or returns partial results, synthesise from what came
back, state which layer is missing, and recommend re-running it.

## Validation subagent brief

```
You are running an adversarial validation on a strategic analysis.
The main agent makes all provider calls and all workspace writes; you make none.

STRATEGIC ANALYSIS
{full strategic analysis text}

{loaded extension instructions, if any}

Method:
1. Vulnerability scan: the weakest assumption.
2. Persona assault: finance (ROI, unit economics), technology (debt, scale,
   maintenance), competitor (moats, copycat risk), customer (value
   proposition). Each gives a specific objection with a data request or test.
3. Logic audit: steel-man the recommendation, then find the flaw that survives.
4. Kill criteria: fatal flaws, major risks, missing data.
Tag each claim with its source from the analysis, or "unsourced".

Return only this JSON, no preamble:
{"weakest_assumption": "...",
 "persona_critiques": {"finance": "...", "technology": "...", "competitor": "...", "customer": "..."},
 "steel_man": "...", "steel_man_flaw": "...",
 "kill_criteria": ["..."], "major_risks": ["..."], "missing_data": ["..."]}
```

## Voice subagent brief

Include the context excerpts that voice would know (with note titles and
dates), so the subagent needs no workspace access.

```
You are one voice reviewing a strategic recommendation.
The main agent makes all provider calls and all workspace writes; you make none.

STRATEGIC ANALYSIS
{full strategic analysis text}

YOUR PERSONA
{name, incentive and behaviour; for a simulated stakeholder: "(simulated)",
 their cited recorded positions, and "where the record is silent, say so"}

CONTEXT YOU KNOW
{excerpts, each with note title and date}

{loaded extension instructions, if any}

Argue only as this voice, from its incentive, citing the context by name.
Do not anticipate or reconcile with other voices. Invent no external facts.

Return only this JSON, no preamble:
{"voice": "...", "simulated": true|false, "position": "...",
 "strongest_objection": "...",
 "evidence": [{"point": "...", "source": "note or record, date | unsourced"}],
 "condition_to_support": "...",
 "next_steps": [{"action": "...", "owner": "..."}]}
```

## Final synthesis

The main agent, not a voice, owns the recommendation. Where voices conflict,
show the conflict and the evidence it turns on; do not average it away.

```markdown
# Deep analysis: [Topic]

## Final recommendation
[One paragraph synthesising analysis, validation and voices]

**Confidence:** [High/Medium/Low] (updated after validation)

## Where the voices disagree
| Voice | Position | Turns on |
|---|---|---|

## Risk mitigation plan
| Risk source | Mitigation |
|---|---|

## Kill criteria
**Stop if any of these occur:**
- [Fatal flaw]

## Next steps
1. [Action with owner and absolute date]

## Full analysis chain
- Strategic analysis: [summary]
- Validation: [summary]
- Voices: [one line each; simulated voices labelled]
```

Next steps are task proposals only if the user approves (card →
"Persistence"). Offer the room for any disagreement the user wants to steer.
