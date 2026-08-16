# scoped-verify

Narrow-scope verification briefs for AI-agent fan-out: **one finding per
agent, budget-capped prompts, cheap retries, honest aggregation.**

Zero dependencies. Python ≥ 3.9. MIT.

## Why this exists

When an AI audit produces 50 findings, the tempting way to verify them is to
hand a "verify agent" the whole audit plus all the source files. That is the
expensive way to be wrong:

- every agent carries the full context (~150k+ tokens in the measured case);
- when an agent stalls, the retry reloads *everything* — cost multiplies by
  attempts, not by findings;
- wide scope invites re-analysis instead of verification, which is where
  stalls come from in the first place.

**Measured incident** (one real audit session, 2026-07-02, 13-agent
workflow): the verify stage was given full audit output + all source files.
4 of 6 verify agents stalled and retried 2–3×, burning **789k tokens — 56%
of the whole workflow — a 5.6× inflation** over what those agents were
expected to cost without retries. A comparison workflow in the same session
whose stage outputs were small and structured had **zero** stalls. Sample size: one session; the ~50% projected
saving from switching to narrow briefs is a projection from those numbers,
not a controlled benchmark. Treat it accordingly.

The fix this library encodes:

1. **Input = structured summary**, not raw output. One finding per brief.
2. **File references are `path:line` pointers**, never pasted file bodies.
3. **The question is narrow**: "is this claim correct?", not
   "re-analyze from scratch".
4. **A retry re-sends the same small brief** — cost stays O(brief).
5. **An exhausted finding becomes `unclear`**, visibly — never silently
   dropped, never fabricated into a pass.

## Install

```bash
pip install scoped-verify        # once published; until then:
pip install git+https://github.com/Qalipso/scoped-verify
```

Or just vendor the `scoped_verify/` directory — it is stdlib-only.

## CLI

Findings are a JSON array (see [`examples/findings.example.json`](examples/findings.example.json)):

```json
{
  "id": "AUDIT-042",
  "claim": "UserPaymentObserver is never instantiated",
  "evidence": ["line 237: created but never used"],
  "source_refs": ["context.py:237"]
}
```

```bash
# 1. Lint findings against the narrow-scope budget (CI-friendly: exit 1 on violation).
#    Catches pasted-file "evidence", multiline "refs", over-budget briefs.
scoped-verify check findings.json

# 2. Generate one brief per finding (+ manifest.json with per-brief token estimates)
scoped-verify briefs findings.json -o briefs/

# 3. Run each briefs/<id>.md through your model however you like,
#    save each response as verdicts/<id>.txt, then:
scoped-verify aggregate verdicts/ -o report.md
```

The report lists refuted findings (with reasons) first, then unresolved,
then confirmed — because corrections are what you actually act on.

## Library

```python
from scoped_verify import Finding, build_briefs, run_briefs, render_report

findings = [
    Finding(
        id="AUDIT-042",
        claim="UserPaymentObserver is never instantiated",
        evidence=["line 237: created but never used"],
        source_refs=["context.py:237"],
    ),
]

briefs = build_briefs(findings)          # budget-checked, truncates oversized evidence

def call(prompt: str) -> str:            # any model, any SDK — your choice
    ...                                  # return the model's text response

verdicts = run_briefs(briefs, call, max_attempts=2)
print(render_report(verdicts))
```

`BudgetPolicy(strict=True)` turns truncation into a hard error — useful as a
pre-dispatch gate so the anti-pattern cannot ship at all:

```python
from scoped_verify import BudgetPolicy, build_briefs
# raises BriefBudgetError on any budget violation:
build_briefs(findings, policy=BudgetPolicy(strict=True))
```

## When NOT to use this

Narrow-scope verification is for **checking individual claims**: audit
findings, code-review assertions, one-refutation-at-a-time adversarial
passes. It is the wrong tool for:

- **synthesis** — needs the full picture;
- **planning** — needs all options side by side;
- **brainstorming** — needs open scope by definition.

## Design notes

- Token estimates use chars/4. That is deliberately crude: the budget exists
  to catch order-of-magnitude mistakes (a pasted 50k-char file), not to
  meter exact usage.
- `parse_verdict` is tolerant (VERDICT:/JSON/Yes-No) but never optimistic:
  anything unparseable is `unclear`, and `unclear` is reported, not hidden.
- The runner is model-agnostic on purpose. Bring your own `call(prompt) ->
  text`; the library's job is the shape and the budget of what you send,
  not the transport.

## Tests

```bash
python3 -m unittest discover -s tests -v
```
