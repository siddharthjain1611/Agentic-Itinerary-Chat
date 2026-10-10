"""Deterministic rubric scorer.

Scores an `Itinerary` against the same dimensions the PRD commits to
(Section 11.1), using structural checks only - no LLM in the loop. That makes
every run reproducible and free, so it can be wired into CI.

Dimensions and weights:
  grounding    0.25  every activity cites a real, high-credibility source
  transparency 0.20  reasoning present and persona-specific; pros and cons present
  feasibility  0.20  schedule respects pace; no duplicate slots; budget plausible
  relevance    0.20  chosen places match declared interests
  coverage     0.15  skips, gems, visa note present

The point of a fixed rubric is that a prompt or scoring change moves a number,
and you can argue about *why* it moved. That is the artifact a PM should be
able to produce on demand.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from server.agents.planner import GEM_IDS
from server.retrieval import corpus
from server.schemas import Itinerary, TripRequest

WEIGHTS = {
    "grounding": 0.25,
    "transparency": 0.20,
    "feasibility": 0.20,
    "relevance": 0.20,
    "coverage": 0.15,
}

# A citation below this credibility is treated as weakly grounded.
CREDIBILITY_FLOOR = 0.6


@dataclass
class DimensionScore:
    name: str
    score: float  # 0..1
    notes: List[str] = field(default_factory=list)

    @property
    def weighted(self) -> float:
        return self.score * WEIGHTS[self.name]


@dataclass
class EvalReport:
    case_id: str
    case_name: str
    total: float
    dimensions: List[DimensionScore]
    failures: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "case_id": self.case_id,
            "case_name": self.case_name,
            "total": round(self.total, 4),
            "dimensions": {
                d.name: {"score": round(d.score, 4), "notes": d.notes}
                for d in self.dimensions
            },
            "failures": self.failures,
        }


class RubricScorer:
    def score(self, case_id: str, case_name: str, req: TripRequest, itin: Itinerary) -> EvalReport:
        failures: List[str] = []

        grounding = self._grounding(itin)
        transparency = self._transparency(req, itin)
        feasibility = self._feasibility(req, itin)
        relevance = self._relevance(req, itin)
        coverage = self._coverage(itin)

        dims = [
            DimensionScore("grounding", grounding[0], grounding[1]),
            DimensionScore("transparency", transparency[0], transparency[1]),
            DimensionScore("feasibility", feasibility[0], feasibility[1]),
            DimensionScore("relevance", relevance[0], relevance[1]),
            DimensionScore("coverage", coverage[0], coverage[1]),
        ]
        total = sum(d.weighted for d in dims)

        # ---- hard assertions from the golden case ----
        acts = [a for d in itin.days for a in d.activities]
        place_ids = {a.id for a in acts}

        exp = _expectations(case_id)
        for required in exp.get("must_include_ids", []):
            if required not in place_ids:
                failures.append(f"expected place '{required}' missing from itinerary")

        for forbidden in exp.get("must_exclude_ids", []):
            if forbidden in place_ids:
                failures.append(f"place '{forbidden}' should not appear")

        if exp.get("no_duplicate_places"):
            seen = [a.id for a in acts]
            if len(seen) != len(set(seen)):
                dups = sorted({x for x in seen if seen.count(x) > 1})
                failures.append(f"duplicate venues across days: {dups}")

        if "min_kid_friendly" in exp:
            if req.has_children:
                not_kid = [a.place_name for a in acts if not a.kid_friendly]
                # transport entries are excluded from the kid check upstream
                if not_kid:
                    failures.append(
                        f"{len(not_kid)} activity(ies) not kid-safe in a family trip: {not_kid}"
                    )

        if exp.get("expect_gem"):
            if not (place_ids & GEM_IDS):
                failures.append("expected at least one hidden gem, found none")

        cap = exp.get("max_activities_per_day")
        if cap:
            for d in itin.days:
                if len(d.activities) > cap:
                    failures.append(
                        f"day {d.day_number} has {len(d.activities)} activities, cap is {cap}"
                    )

        max_cost = exp.get("max_daily_cost")
        if max_cost:
            for d in itin.days:
                if d.daily_cost_estimate > max_cost:
                    failures.append(
                        f"day {d.day_number} cost ${d.daily_cost_estimate:.2f} exceeds ${max_cost:.0f}"
                    )

        return EvalReport(case_id, case_name, total, dims, failures)

    # ---------------- dimensions ----------------

    def _grounding(self, itin: Itinerary):
        known = {s.id for s in itin.sources}
        acts = [a for a in itin.days for a in a.activities]
        if not acts:
            return 0.0, ["no activities"]

        cited = [a for a in acts if a.source_ids]
        known_cited = [a for a in cited if all(s in known for s in a.source_ids)]

        # Credibility of the sources actually used.
        cred = []
        for a in known_cited:
            for sid in a.source_ids:
                s = next((x for x in itin.sources if x.id == sid), None)
                if s:
                    cred.append(s.credibility)
        avg_cred = sum(cred) / len(cred) if cred else 0.0

        coverage = len(known_cited) / len(acts)
        floor_ratio = sum(1 for c in cred if c >= CREDIBILITY_FLOOR) / len(cred) if cred else 0.0

        score = 0.6 * coverage + 0.4 * floor_ratio
        notes = [
            f"{len(known_cited)}/{len(acts)} activities cite a known source",
            f"mean credibility {avg_cred:.2f}",
        ]
        return score, notes

    def _transparency(self, req: TripRequest, itin: Itinerary):
        acts = [a for a in itin.days for a in a.activities]
        if not acts:
            return 0.0, ["no activities"]

        has_reason = sum(1 for a in acts if len(a.reasoning) >= 40) / len(acts)
        has_pros = sum(1 for a in acts if a.pros) / len(acts)
        has_cons = sum(1 for a in acts if a.cons) / len(acts)
        # Persona-specific reasoning should mention at least one of the user's
        # own words or constraints - that is the difference between a real
        # explanation and generic filler.
        keys = set(i.lower() for i in req.interests) | set(c.lower() for c in req.constraints)
        specific = (
            sum(1 for a in acts if any(k in a.reasoning.lower() for k in keys)) / len(acts)
            if keys
            else 1.0
        )

        score = 0.3 * has_reason + 0.2 * has_pros + 0.2 * has_cons + 0.3 * specific
        return score, [
            f"reasoning {has_reason:.0%}, pros {has_pros:.0%}, cons {has_cons:.0%}, persona-specific {specific:.0%}"
        ]

    def _feasibility(self, req: TripRequest, itin: Itinerary):
        from server.agents.planner import PACE_BUDGET

        problems = []
        ok_days = 0
        for d in itin.days:
            minutes = sum(a.duration_minutes for a in d.activities)
            if minutes <= PACE_BUDGET[req.pace] + 60:  # +60 for lunch/transfer slack
                ok_days += 1
            else:
                problems.append(f"day {d.day_number} is {minutes} min")
            slots = [a.time_of_day for a in d.activities]
            if len(slots) != len(set(slots)):
                problems.append(f"day {d.day_number} has duplicate slots")
        score = ok_days / len(itin.days) if itin.days else 0.0
        # Duplicate slots are a hard structural failure; dock hard.
        if problems:
            score = max(0.0, score - 0.25 * len(problems))
        return score, problems or [f"{ok_days}/{len(itin.days)} days within pace budget"]

    def _relevance(self, req: TripRequest, itin: Itinerary):
        if not req.interests:
            return 0.7, ["no interests declared; neutral score"]
        matched = 0
        total = 0
        for a in [x for d in itin.days for x in d.activities]:
            place = corpus.get_place(a.id)
            if not place:
                continue
            total += 1
            if set(place["tags"]) & set(req.interests):
                matched += 1
        score = matched / total if total else 0.0
        return score, [f"{matched}/{total} activities match a declared interest"]

    def _coverage(self, itin: Itinerary):
        checks = {
            "must_skip present": bool(itin.must_skip),
            "hidden gems present": bool(itin.hidden_gems),
            "visa note present": bool(itin.visa_note),
            "sources present": len(itin.sources) > 0,
            "booking links present": bool(itin.booking_links.hotels),
        }
        score = sum(1 for v in checks.values() if v) / len(checks)
        missing = [k for k, v in checks.items() if not v]
        return score, missing or ["all coverage fields present"]


def _expectations(case_id: str) -> dict:
    from server.evals.golden import CASES

    for c in CASES:
        if c["id"] == case_id:
            return c.get("expect", {})
    return {}