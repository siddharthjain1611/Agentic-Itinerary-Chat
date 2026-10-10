"""Head-to-head: deterministic planner vs LLM author.

    python3 -m server.llm.compare

Runs both arms over the golden dataset, scores them with the same rubric, and
prints the delta. This is the artifact to show when asked "what does the model
actually buy you?" - the answer becomes a number instead of an opinion.

Exits 0 and explains itself when no API key is present, so it can sit in the
repo without gating anyone's setup.
"""

from __future__ import annotations

import sys

from server.agents.planner import ItineraryPlanner
from server.evals.golden import CASES
from server.evals.scorer import RubricScorer
from server.llm.author import LLMPlanner
from server.schemas import TripRequest


def main() -> int:
    baseline = ItineraryPlanner()
    scorer = RubricScorer()
    llm = LLMPlanner()

    print("=" * 70)
    print("PLANNER (deterministic, grounded)  vs  LLM AUTHOR")
    print("=" * 70)

    base_scores, llm_scores, dropped_total = [], [], 0

    for case in CASES:
        req = TripRequest(**case["request"])

        itin, _ = baseline.plan(req)
        b = scorer.score(case["id"], case["name"], req, itin)
        base_scores.append(b.total)

        if not llm.available:
            continue

        try:
            li, tele = llm.plan(req)
        except Exception as exc:
            print(f"  {case['id']:<26} baseline {b.total:.3f}   llm FAILED: {exc}")
            continue

        l = scorer.score(case["id"], case["name"], req, li)
        llm_scores.append(l.total)
        dropped_total += tele.get("dropped_citations", 0)

        print(
            f"  {case['id']:<26} baseline {b.total:.3f}   llm {l.total:.3f}   "
            f"delta {l.total - b.total:+.3f}   "
            f"dropped {tele.get('dropped_citations', 0)}   "
            f"{tele.get('latency_ms', 0)}ms"
        )

    print("-" * 70)
    if base_scores:
        bm = sum(base_scores) / len(base_scores)
        print(f"{'planner mean':<26}{bm:>10.3f}")
    if llm_scores:
        lm = sum(llm_scores) / len(llm_scores)
        delta = lm - (sum(base_scores) / len(base_scores))
        print(f"{'llm mean':<26}{lm:>10.3f}")
        print(f"{'delta':<26}{delta:>+10.3f}")
        print(f"{'hallucinated refs dropped':<26}{dropped_total:>10}")
    print("=" * 70)

    if not llm.available:
        print()
        print("No OPENROUTER_API_KEY set - only the deterministic arm ran.")
        print("To compare arms:")
        print("  export OPENROUTER_API_KEY=sk-or-...")
        print("  python3 -m server.llm.compare")
        print()
        print("What the delta measures:")
        print("  - rubric score, same scorer, same golden cases")
        print("  - dropped_citations: venues whose cited source did not exist")
        print("  - latency and token cost of the LLM arm")
        return 0

    return 0


if __name__ == "__main__":
    sys.exit(main())