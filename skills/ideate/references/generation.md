# Collision: idea generation

Goal: K ideas per (reference text × domain set) combo, each from a subagent
in its own isolated context, where K is the depth's target from
`read_setting(key="thinking.idea_targets")` (`quick` or `deep`). Each combo is
its own diverge run, so the target applies per combo. Isolation is the
mechanism: see the card's gotchas.

## Reference texts

Each reference text is a compressed brief of at most about 400 words:

- the objective, in one sentence;
- 3 to 5 specific, named facts from the selected notes;
- 3 to 5 implicit assumptions the project takes for granted (these become
  axiom inversions);
- the audience and the desired outcome.

In deep mode, when the objective has genuinely different sub-challenges (for
example external positioning and internal alignment), let the reference texts
capture those differences.

## Domain sets and combos

| Mode | Reference texts | Domain sets | Combos |
|---|---|---|---|
| Quick | 2 | 1 (all families) | 2 |
| Deep | 3 | 2 or 3 (2 families each) | 6 to 9 |

## Launch

Launch one subagent per combo, all in a single message. Fill in the brief
below without changing its structure. Each subagent gets only its reference
text and its domain set.

```
ISOLATED IDEATION CONTEXT. Do not load workspace memory, calendar or any
external source. The main agent makes all provider calls and all writes.
Your only job: generate exactly {K} ideas.

PROJECT OBJECTIVE
{brief.objective}

USER'S DOMAIN AND VOCABULARY
{brief.user_domain}
Ideas must read as if conceived natively in this domain, never as translations.

REFERENCE MATERIAL
{reference text, at most about 400 words}

STYLE RULES
- Short, assertive sentences. No hedging: "might", "could", "perhaps" are banned.
- Each idea starts from the domain mechanism; the mechanism is the engine, not decoration.
- No fabricated statistics or vague citations ("studies show"). Name the
  researcher, organisation or documented event behind any fact.
- At most 2 ideas on the same theme, and at most 2 using the same type of analogy.
- Each idea is a single refutable thesis: not a list, a direction or an observation.

LANGUAGE RULES
- Transfer the mechanism, not the terminology.
- Generic structural terms are welcome: threshold, feedback loop, selection
  pressure, cascade, equilibrium, signal-to-noise ratio.
- Replace specialised source-domain terms with a plain description of what they
  do, in the user's vocabulary. Only if no plain equivalent exists and the term
  adds precision, use it once with "(i.e., <five words at most>)".
- Test: someone who has never heard of the source domain understands the idea fully.
- Never write "In <source domain>, X happens. Therefore your business should Y."

OFF-LIMITS TOPICS (no variations of these)
{brief.forbidden_topics, one per line}

OFF-LIMITS FRAMEWORKS
{decision frameworks already applied to this topic in workspace decisions}

BISOCIATION DOMAINS
Each active principle names the mechanism you must structurally embed in the
ideas drawn from it, not mention in passing.
{domain set: name, specialist, active_principle for each}

AXIOM INVERSIONS
Implicit assumptions in the reference material, flipped. Generate at least 3
ideas from these.
{5 or more assumption -> inversion pairs}

{loaded extension instructions, if any}

Return only this JSON, no preamble, with exactly {K} entries:
{"ideas": [{"n": 1, "domain": "<domain name from the set, or 'inversion'>",
            "text": "<2-4 assertive sentences in the user's vocabulary>"}]}
```

## Pooling

Pool all returned ideas. Give each an id `{reference_label}-{domain_slug}-{n}`
and keep `{domain, reference_label, text}` with it for scoring and capture.
If a subagent fails, continue with the combos that returned and note the gap
in the session summary. Log the brief's domains as one `technique` entry and
the pool size as a `note`; individual raw ideas are logged once they survive
curation (`review.md`), because the raw pool is regenerable and floods the log.
