"""Run the eval suite.

    python3 -m server.evals.run

Prints a per-case rubric table and writes a timestamped JSON report plus
`evals/latest.json`. Exit code is non-zero when any case fails, so this is
CI-ready. No network and no API key - the suite is deterministic.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from server.agents.planner import ItineraryPlanner
from server.evals.golden import CASES
from server.evals.scorer import RubricScorer
from server.schemas import TripRequest

OUT_DIR = Path(__file__).resolve().parents[2] / "evals"


def main() -> int:
    planner = ItineraryPlanner()
    scorer = RubricScorer()

    reports = []
    width = 62

    print("=" * width)
    print("TRAVEL COPILOT - EVAL SUITE")
    print("=" * width)
    print(f"{'case':<30}{'score':>8}{'result':>10}")
    print("-" * width)

    for case in CASES:
        req = TripRequest(**case["request"])
        try:
            itin, warnings = planner.plan(req)
        except Exception as exc:  # generation failure is itself a result
            print(f"{case['id']:<30}{'ERROR':>8}{str(exc)[:8]:>10}")
            reports.append(
                {
                    "case_id": case["id"],
                    "case_name": case["name"],
                    "total": 0.0,
                    "error": str(exc),
                    "failures": ["generation raised"],
                }
            )
            continue

        report = scorer.score(case["id"], case["name"], req, itin)
        reports.append(report.to_dict())
        if warnings:
            report_dict = reports[-1]
            report_dict["warnings"] = warnings

        status = "PASS" if not report.failures else "FAIL"
        print(f"{case['id']:<30}{report.total:>8.3f}{status:>10}")

    # Per-dimension averages expose *where* quality lives, not just the total.
    agg: dict = {}
    for r in reports:
        if "dimensions" not in r:
            continue
        for name, payload in r["dimensions"].items():
            agg.setdefault(name, []).append(payload["score"])

    print("-" * width)
    print(f"{'DIMENSION':<30}{'mean':>8}")
    for name, scores in agg.items():
        print(f"{name:<30}{sum(scores) / len(scores):>8.3f}")

    passed = sum(1 for r in reports if not r.get("failures"))
    mean_total = (
        sum(r["total"] for r in reports) / len(reports) if reports else 0.0
    )
    print("-" * width)
    print(f"{'MEAN TOTAL':<30}{mean_total:>8.3f}")
    print(f"{'PASSED':<30}{f'{passed}/{len(reports)}':>8}")
    print("=" * width)

    for r in reports:
        for f in r.get("failures", []):
            print(f"  FAILURE [{r['case_id']}]: {f}")

    OUT_DIR.mkdir(exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mean_total": round(mean_total, 4),
        "passed": passed,
        "total_cases": len(reports),
        "reports": reports,
    }
    (OUT_DIR / "latest.json").write_text(json.dumps(payload, indent=2))
    stamp = payload["generated_at"].replace(":", "").replace("-", "")
    (OUT_DIR / f"run-{stamp}.json").write_text(json.dumps(payload, indent=2))
    print(f"\nreport written to {OUT_DIR / 'latest.json'}")

    return 0 if passed == len(reports) else 1


if __name__ == "__main__":
    sys.exit(main())