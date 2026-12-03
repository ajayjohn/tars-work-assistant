# Validation (quick stress test)

The one-shot version of the forge (`forge.md`): use it when the user wants a
verdict now rather than an interactive session. A stress-test engine: find
failure modes, logical fallacies and hidden risks by simulating a hostile
boardroom. The purpose is adversarial; a critique that
is only constructive has failed.

## Steps

1. **Vulnerability scan.** Find the weakest assumption: what is taken for
   granted, what data is missing, what hope is disguised as fact.
2. **Persona assault.** Every persona attacks, each with a specific objection
   and the data request or test that would settle it.

   | Persona | Focus |
   |---|---|
   | CFO | ROI, burn rate, unit economics |
   | CTO | Technical debt, scalability, maintenance |
   | Competitor | Differentiation, moats, copycat risk |
   | Customer | Usability, value proposition, jobs to be done |

3. **Logic audit.** Steel-man the idea first (its strongest possible
   version), then find the flaw that survives even the steel-man. Attacking
   a weak version proves nothing.
4. **Verdict.** Actionable findings only, sorted into kill criteria.

## Output

```markdown
## Validation: [Strategy or decision]

### Weakest assumption
[The single most vulnerable point]

### Persona critiques
**CFO:** > [Objection, with data request]
**CTO:** > [Objection about technical viability]
**Competitor:** > [Objection about defensibility]
**Customer:** > [Objection about the value proposition]

### Logic audit
**Steel-man version:** [Strongest case]
**Where even the steel-man breaks:** [The surviving flaw]

### Kill criteria
**Fatal flaws** (stop if unresolved):
- [Flaw]

**Major risks** (require mitigation):
- [Risk]

**Missing data** (must prove first):
- [Data need]
```

The kill-criteria section is mandatory: it is what turns critique into a
decision rule.
