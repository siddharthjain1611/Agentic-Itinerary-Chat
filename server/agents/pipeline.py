"""Pipeline orchestration with tracing.

Every step is timed and recorded. The trace is the artifact a PM actually reads:
it shows where the latency went, which sources were consulted, and what the
system knew at each stage. Appended to `traces/` as JSONL so a run can be
replayed and compared against another run.
"""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Optional

from server.agents.planner import ItineraryPlanner
from server.retrieval import corpus
from server.retrieval.store import get_retriever
from server.schemas import Itinerary, Trace, TraceEvent, TripRequest

# server/agents/pipeline.py -> parents[2] is the project root
TRACE_DIR = Path(__file__).resolve().parents[2] / "traces"


class Planner:
    def __init__(self, persist: bool = True):
        self.planner = ItineraryPlanner()
        self.retriever = get_retriever()
        self.persist = persist

    def run(self, req: TripRequest, request_id: Optional[str] = None) -> Trace:
        rid = request_id or str(uuid.uuid4())
        trace = Trace(request_id=rid)
        t_all = time.perf_counter()

        # 1. Retrieval
        t0 = time.perf_counter()
        query = " ".join(req.interests) or f"{req.destination_city} highlights"
        if req.has_children:
            query += " family kids"
        hits = self.retriever.search(req.destination_city, query, limit=len(corpus.PLACES))
        trace.events.append(
            TraceEvent(
                step="retrieve",
                detail={"query": query, "city": req.destination_city},
                duration_ms=int((time.perf_counter() - t0) * 1000),
                counts={"candidates": len(hits)},
                source_ids=sorted({s for h in hits for s in h["place"]["source_ids"]}),
            )
        )

        # 2. Planning
        t0 = time.perf_counter()
        itinerary, warnings = self.planner.plan(req)
        trace.events.append(
            TraceEvent(
                step="plan",
                detail={"days": req.duration_days, "pace": req.pace.value},
                duration_ms=int((time.perf_counter() - t0) * 1000),
                counts={
                    "days": len(itinerary.days),
                    "activities": sum(len(d.activities) for d in itinerary.days),
                    "sources": len(itinerary.sources),
                    "gems": len(itinerary.hidden_gems),
                },
            )
        )

        # 3. Validation - structural checks over the produced artifact
        t0 = time.perf_counter()
        checks = self._validate(itinerary, req)
        trace.events.append(
            TraceEvent(
                step="validate",
                detail=checks,
                duration_ms=int((time.perf_counter() - t0) * 1000),
                counts={"checks_passed": sum(1 for v in checks.values() if v is True)},
            )
        )
        trace.warnings.extend(warnings)

        trace.total_cost_usd = itinerary.meta.total_cost_estimate
        trace.itinerary = itinerary
        total_ms = int((time.perf_counter() - t_all) * 1000)
        trace.events.append(
            TraceEvent(step="complete", detail={"total_ms": total_ms}, duration_ms=total_ms)
        )

        if self.persist:
            self._persist(trace)
        return trace

    @staticmethod
    def _validate(it: Itinerary, req: TripRequest) -> dict:
        """Post-hoc invariants. The schema guarantees shape; this guarantees sense."""
        acts = [a for d in it.days for a in d.activities]
        known = {s.id for s in it.sources}
        return {
            # Every citation resolves to a source present in the artifact.
            "citations_resolve": all(
                sid in known for a in acts for sid in a.source_ids
            ),
            # Kid safety holds when children are travelling.
            "kid_safe": (not req.has_children) or all(a.kid_friendly for a in acts),
            # Every activity carries a real explanation.
            "all_reasoned": all(len(a.reasoning) >= 40 for a in acts),
            # Sources clear the credibility floor we advertise.
            "sources_credible": all(s.credibility >= 0.5 for s in it.sources),
            # Cost is internally consistent with the days.
            "cost_consistent": abs(
                it.meta.total_cost_estimate - sum(d.daily_cost_estimate for d in it.days)
            ) < 0.01,
        }

    @staticmethod
    def _persist(trace: Trace) -> None:
        try:
            TRACE_DIR.mkdir(exist_ok=True)
            path = TRACE_DIR / "runs.jsonl"
            payload = {
                "request_id": trace.request_id,
                "warnings": trace.warnings,
                "total_cost_usd": trace.total_cost_usd,
                "events": [e.model_dump() for e in trace.events],
                "destination": trace.itinerary.meta.destination_city if trace.itinerary else None,
            }
            with path.open("a") as fh:
                fh.write(json.dumps(payload) + "\n")
        except Exception:
            # Tracing must never break a request.
            pass