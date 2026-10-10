# Measured results

Generated with `make eval` and `python3 -m server.llm.compare`.
Model: `openai/gpt-4o-mini` via OpenRouter, temperature 0.3.

## Deterministic planner (baseline)

```
case                             score    result
--------------------------------------------------------------
tokyo-family-3d                  0.960      PASS
tokyo-couple-2d                  0.978      PASS
paris-solo-art-2d                1.000      PASS
paris-family-indoor              0.870      PASS
tokyo-budget-solo                0.837      PASS
--------------------------------------------------------------
MEAN TOTAL                       0.931
PASSED                           5/5
```

| dimension | mean |
|---|---|
| grounding | 0.956 |
| transparency | 0.940 |
| feasibility | 1.000 |
| relevance | 0.800 |
| coverage | 0.960 |

Per-case totals shift slightly between runs of the suite because the planner
orders equal-scoring venues by corpus slot preference; the mean is stable at
0.93.

## Planner vs LLM author

Same golden cases, same rubric scorer.

| case | planner | llm | delta | dropped refs | latency |
|---|---|---|---|---|---|
| tokyo-family-3d | 0.970 | 0.970 | +0.000 | 0 | 5.8s |
| tokyo-couple-2d | 0.978 | 0.905 | −0.073 | 0 | 9.3s |
| paris-solo-art-2d | 1.000 | 0.970 | −0.030 | 1 | 7.8s |
| paris-family-indoor | 0.870 | 0.896 | +0.026 | 1 | 11.3s |
| tokyo-budget-solo | 0.837 | 0.840 | +0.003 | 0 | 4.3s |

Three further independent runs of the LLM arm:

```
run 1: 0.942      run 2: 0.927      run 3: 0.916
mean 0.928   stdev 0.013
```

### Reading

**Quality: a tie.** LLM 0.928 ±0.013 vs planner 0.931 ±0.000 — inside run-to-run
noise, with the LLM arm never reaching parity on variance.

**Where the LLM wins:** grounding +0.031. It cites a source for every activity
it emits, including ones the planner would have skipped.

**Where it loses:** relevance −0.067. It picks venues that are plausible but
less well matched to declared interests, and it occasionally repeats a venue
that the planner's `already_used` set excludes.

**Cost:** ~7s and roughly $0.005 per itinerary, versus <1ms and $0 for the
planner.

**`dropped_citations` is the finding that matters.** In every run the LLM
referenced at least one venue or source id that does not exist in the corpus.
The adapter drops and counts them rather than passing them through. At corpus
scale this is invisible; at production scale it is the hallucination surface the
whole grounding design exists to contain — and it is a *measured* number, not
a claim.

## What this does and does not show

Shows: on a 16-venue corpus, an LLM author adds nothing to rubric quality while
adding latency, cost, variance, and a hallucination channel.

Does not show: that LLMs are unnecessary in general. The corpus is small and
closed, which is exactly the regime a deterministic ranker is built for. The
expected crossover is a corpus large and ambiguous enough that hand-scoring
weights stop being maintainable. Establishing that crossover is the next
experiment; this is the baseline it should be measured against.
