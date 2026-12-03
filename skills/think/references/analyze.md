# Strategic analysis

Use for strategy, tradeoffs, risk reviews and executive decision support.
This is deliberate, layered reasoning: do not output a recommendation before
every layer is done, because the value is in what the later layers overturn.

## Before the layers

Build a bounded context bundle for the topic (card → "Context budgets").
Start a log for this multi-step analysis: `session_log(action="start",
topic=<topic>, skill="think", kind="analysis")`, and append each layer's
key finding, assumption and crack as you go; close it with outcome
`complete` when the recommendation is delivered.

Select one or two frameworks from the catalog in `../manifesto.md` and say:
"I am approaching this using [Framework] because [Reason]."

## Layers

1. **Initial hypothesis.** State the obvious answer first: the intuitive
   response a reasonable person would give. Writing it down makes it
   something the next layers can attack.
2. **Three branches.** Produce all three; if a branch finds nothing, say why.
   - *Support*: data, precedents or logic for the hypothesis.
   - *Challenge*: what if it is wrong, what breaks, what is missing.
   - *Lateral*: a completely different approach; what a competitor would do.
3. **Constraints.** Stress-test the strongest branch against regulatory or
   compliance risk, technical feasibility and dependencies, team capacity and
   timeline, political and organisational support, and budget or ROI.
4. **Synthesis.** A hardened recommendation with confidence (High, Medium,
   Low), key assumptions, and the conditions under which it fails.

## Output

```markdown
## Analysis: [Topic]

**BLUF:** [One-sentence bottom line]

### Framework applied
[Framework and why]

### Initial hypothesis
[The obvious answer]

### Supporting evidence
- [Point, with source]

### Challenges and risks
- [Risk, with source]

### Alternative approaches
- [Alternative]

### Constraint analysis
| Constraint | Assessment |
|---|---|
| Regulatory | |
| Technical | |
| Timeline | |
| Political | |
| Budget | |

### Recommendation
[Synthesised recommendation]

**Confidence:** [High/Medium/Low]

**Key assumptions:**
- [Assumption]

### Risk and counter-thesis
[What could go wrong; conditions under which this fails]

### Smallest useful next step
[One step, with owner]
```

Do not persist decisions or tasks without review (card → "Persistence").
