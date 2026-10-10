# Travel Copilot — grounded itinerary generation

A locally-running server that produces day-by-day itineraries where **every
recommendation is traceable to a real, credibility-scored source**, and where a
deterministic eval harness proves the quality claims rather than asserting them.

Runs fully offline in under a second. An `OPENROUTER_API_KEY` optionally
upgrades the *conversation* layer - never the itinerary itself.

```sh
make install
make dev          # http://localhost:8000
make check        # tests + evals (the CI gate)
```

---

## Where the LLM sits, and why

Measured, not assumed. `evals/RESULTS.md` records the head-to-head:

| Layer | Implementation | Why |
|---|---|---|
| **Conversation** (understanding messy text) | LLM when a key is present, rule-based fallback otherwise | The rules mis-read "next spring" as 7 days and "4 nights" as 5. The LLM gets those right. |
| **Itinerary** (selecting, scheduling, citing) | Deterministic, always | Measured **-0.067 relevance** for the LLM arm, plus fabricated citations in every run. |

So the model does the job it is measurably good at, and the job it is
measurably bad at stays in code. Adding a key improves the chat; it does not
change what a recommendation is allowed to claim.

## What this is, and what it deliberately isn't

This is **not** a chat wrapper. There is no LLM in the critical path. Every fact
about every place comes from a hand-curated corpus (`server/retrieval/corpus.py`)
with a citation attached, and a rubric scorer grades the output against a golden
dataset.

That is a deliberate architectural choice, not a limitation to be apologetic
about. It is what lets the system make three guarantees an LLM-first build
cannot make on day one:

| Guarantee | How it is enforced | Where it is tested |
|---|---|---|
| A recommendation without a source cannot exist | Pydantic `source_ids` is `min_length=1` | `test_activity_requires_a_source` |
| Citations resolve to real sources | Validator checks every id resolves | `test_citations_resolve_to_known_sources` |
| Children never get adult venues | Hard filter at selection, not a score penalty | `test_kids_never_get_adult_venues` |
| Unsupported destinations fail loudly | No corpus match → typed `ValueError` | `test_unsupported_city_raises_clear_error` |
| Quality does not regress silently | Golden suite, exit code 1 on failure | `make eval` |

---

## Architecture

```
server/
├── schemas.py            Pydantic contracts — the invariants live here
├── api.py                FastAPI: /health /destinations /plan /traces
├── retrieval/
│   ├── corpus.py         Curated places + sources + credibility scores
│   └── store.py          BM25 retrieval, credibility-weighted ranking
├── agents/
│   ├── planner.py        Persona-aware selection, scheduling, reasoning
│   ├── pipeline.py       Orchestration + tracing
│   ├── intake.py         Rule-based slot extraction (fallback path)
│   └── sessions.py       Multi-turn fact accumulation
└── evals/
    ├── golden.py         Hand-written trip specifications
    ├── scorer.py         Weighted rubric, structural checks only
    └── run.py            Runner; exit 1 on any failure
```

**Retrieval.** Okapi BM25 over a small in-memory index. Places rank by lexical
relevance × source credibility. Credibility is assigned by curation policy
(official tourism board 1.00 → creator video 0.55) and acts as a *multiplier*,
so a perfect text match from a weak source still ranks below a solid match from
the official guide. Places below the floor are dropped at query time — this is
what makes "verified sources only" enforceable rather than aspirational.

**Planning.** Places are scored against the persona on six weighted signals
(interest match 0.40, kid-fit, indoor, hidden-gem, credibility, pace), then
scheduled into time slots under a pace budget. Every selected activity carries a
`reasoning` string written in terms of *that traveller's* stated interests and
constraints — not generic filler.

**Tracing.** Every request emits a `Trace` with per-step latency, candidate
counts, and five structural validation checks. Traces append to
`traces/runs.jsonl`.

---

## Try it

```sh
curl -X POST localhost:8000/plan -H 'Content-Type: application/json' -d '{
  "destination_city": "Tokyo",
  "origin_city": "New York",
  "duration_days": 3,
  "group_type": "family",
  "party_size": 3,
  "has_children": true,
  "budget_level": "medium",
  "pace": "balanced",
  "interests": ["culture", "food", "photography"]
}'
```

Returns a validated `Itinerary`, a `Trace`, and any warnings — for example when
the corpus has fewer venues than the trip needs, which is reported rather than
padded over.

---

## Evals

```sh
make eval
```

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

Five weighted dimensions — grounding 0.25, transparency 0.20, feasibility 0.20,
relevance 0.20, coverage 0.15. Reports land in `evals/latest.json` so two runs
can be diffed.

**The eval suite earned its keep already.** It caught that kid-safety was
implemented as a soft score penalty, which was still scheduling a cemetery walk
into a family itinerary. The fix was to make it a hard filter — a correctness
change the schema alone could never have surfaced.

---

## Known limits

- **Two cities, 16 venues.** The corpus is intentionally small so citations stay
  verifiable by hand. Coverage is the binding constraint, and the system reports
  exhaustion rather than inventing venues to fill a day.
- **No LLM path in production.** `server/llm/` is the intended seam for an
  LLM-authored variant, judged against this planner as the reference baseline.
  Adding one is a comparison, not a rewrite.
- **Costs are static.** They come from the corpus, not live pricing. Booking
  links are *search* URLs; the system never asserts availability or price.
- **English only, leisure trips only.**

---

Built as a product exercise in grounded generation: the thesis is that
transparency and traceability beat generation fluency, and that a small
evaluable system is more useful than a large unmeasurable one.