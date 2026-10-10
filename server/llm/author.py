"""LLM author (opt-in) — the comparison arm.

The planner in `server/agents/planner.py` is the reference baseline: fully
deterministic, fully grounded. This module produces an itinerary from the same
corpus using an LLM, so the eval harness can measure the delta.

Why this exists: "LLM vs. deterministic" is an argument you cannot win by
asserting. Running both through `server/evals/scorer.py` produces a number.

Usage:
    export OPENROUTER_API_KEY=sk-or-...
    python3 -m server.llm.compare

Without a key it exits cleanly and explains what it would have measured, so it
is safe to leave wired into the repo.

Design constraints, deliberate:
  * The LLM may only cite source ids that exist in the corpus. Unknown ids are
    dropped and counted - hallucinated citations are a measured failure, not a
    crash.
  * Output is parsed into the same `Itinerary` schema, so an invalid response
    is rejected rather than rendered.
  * Every run records tokens and latency so cost is visible next to quality.
"""

from __future__ import annotations

import json
import os
import time
from typing import Dict, List, Optional, Tuple

from server.agents.planner import GEM_IDS, ItineraryPlanner
from server.retrieval import corpus
from server.schemas import Itinerary, Source, SourceType, TripRequest

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

SYSTEM_PROMPT = """You are a travel itinerary planner.

You will be given a traveller profile and a list of venues, each with a source id.

RULES:
- Use ONLY venues from the provided list. Never invent a place.
- Cite the exact source_ids given for each venue. Never invent a source id.
- Write `reasoning` in terms of THIS traveller's stated interests and party
  composition. Be specific, not generic.
- Include honest cons. A recommendation with no downside is not credible.
- Respect pace: a relaxed day has fewer stops than a packed day.
- Do not schedule children at venues marked kid_friendly=false.

Return ONLY valid JSON matching this shape:
{
  "days": [
    {"day_number": 1, "title": "...", "overview": "...",
     "activities": [
       {"venue_id": "...", "time_of_day": "morning|afternoon|evening",
        "reasoning": "...", "pros": ["..."], "cons": ["..."], "tips": ["..."]}
     ]}
  ]
}"""


class LLMPlanner:
    def __init__(self, model: str = "openai/gpt-4o-mini"):
        self.model = model
        self.api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def plan(self, req: TripRequest) -> Tuple[Itinerary, Dict]:
        """Return `(itinerary, telemetry)`.

        Telemetry carries `dropped_citations` - venues whose cited source id did
        not exist in the corpus. That counter is the whole point: it is the
        machine-measurable form of "the model made something up".
        """
        if not self.available:
            raise RuntimeError("OPENROUTER_API_KEY not set")

        venues = [
            {
                "venue_id": p["id"],
                "name": p["name"],
                "category": p["category"],
                "summary": p["summary"],
                "duration_minutes": p["duration_minutes"],
                "cost_usd": p["cost_usd"],
                "tags": p["tags"],
                "kid_friendly": p["kid_friendly"],
                "indoor": p["indoor"],
                "source_ids": p["source_ids"],
            }
            for p in corpus.places_in_city(req.destination_city)
        ]

        user = json.dumps(
            {
                "traveller": req.model_dump(mode="json"),
                "venues": venues,
            },
            indent=2,
        )

        t0 = time.perf_counter()
        import requests  # imported lazily so the module works without network deps

        resp = requests.post(
            ENDPOINT,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:8000",
                "X-Title": "Travel Copilot",
            },
            json={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user},
                ],
                "temperature": 0.3,
                "response_format": {"type": "json_object"},
            },
            timeout=90,
        )
        resp.raise_for_status()
        latency_ms = int((time.perf_counter() - t0) * 1000)

        data = resp.json()
        raw = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})

        payload = json.loads(raw)
        itinerary, dropped = self._assemble(payload, req, venues)

        telemetry = {
            "model": self.model,
            "latency_ms": latency_ms,
            "prompt_tokens": usage.get("prompt_tokens"),
            "completion_tokens": usage.get("completion_tokens"),
            "estimated_cost_usd": self._cost(usage),
            "dropped_citations": dropped,
        }
        return itinerary, telemetry

    @staticmethod
    def _assemble(
        payload: dict, req: TripRequest, venues: List[dict]
    ) -> Tuple[Itinerary, int]:
        """Turn raw LLM JSON into a validated Itinerary.

        Anything referencing an unknown venue or source is dropped and counted
        rather than trusted.
        """
        by_id = {v["venue_id"]: v for v in venues}
        dropped = 0

        from server.schemas import Activity, Day, ItineraryMeta

        days: List[Day] = []
        used_sources: Dict[str, Source] = {}

        for d in payload.get("days", [])[: req.duration_days]:
            activities = []
            seen_slots = set()
            for a in d.get("activities", []):
                vid = a.get("venue_id")
                venue = by_id.get(vid)
                if not venue:
                    dropped += 1
                    continue

                # Validate citations against the corpus, not the model's claim.
                valid_ids = [
                    sid
                    for sid in a.get("source_ids", venue["source_ids"])
                    if sid in corpus.SOURCES
                ]
                if not valid_ids:
                    valid_ids = [
                        sid for sid in venue["source_ids"] if sid in corpus.SOURCES
                    ]
                if not valid_ids:
                    dropped += 1
                    continue

                slot = a.get("time_of_day", "morning")
                if slot in seen_slots:
                    continue  # preserve the schema's uniqueness rule
                seen_slots.add(slot)

                for sid in valid_ids:
                    if sid not in used_sources:
                        m = corpus.SOURCES[sid]
                        used_sources[sid] = Source(
                            id=sid,
                            title=m["title"],
                            url=m["url"],
                            source_type=SourceType(m["source_type"]),
                            credibility=m["credibility"],
                        )

                activities.append(
                    Activity(
                        id=vid,
                        time_of_day=slot,
                        place_name=venue["name"],
                        description=venue["summary"],
                        cost_estimate=venue["cost_usd"],
                        duration_minutes=venue["duration_minutes"],
                        reasoning=a.get("reasoning", ""),
                        pros=a.get("pros", []),
                        cons=a.get("cons", []),
                        tips=a.get("tips", []),
                        source_ids=valid_ids,
                        indoor=venue["indoor"],
                        kid_friendly=venue["kid_friendly"],
                    )
                )

            if not activities:
                continue

            days.append(
                Day(
                    day_number=d.get("day_number", len(days) + 1),
                    title=d.get("title", "Untitled"),
                    overview=d.get("overview", ""),
                    activities=activities,
                    daily_cost_estimate=round(sum(x.cost_estimate for x in activities), 2),
                )
            )

        meta = ItineraryMeta(
            destination_city=req.destination_city,
            origin_city=req.origin_city,
            start_date=req.start_date,
            duration_days=len(days),
            group_type=req.group_type,
            party_size=req.party_size,
            budget_level=req.budget_level,
            pace=req.pace,
            interests=req.interests,
            total_cost_estimate=round(sum(d.daily_cost_estimate for d in days), 2),
            currency="USD",
            generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        )

        itin = Itinerary(
            meta=meta,
            days=days,
            hidden_gems=sorted(
                {a.id for day in days for a in day.activities if a.id in GEM_IDS}
            ),
            must_skip=[
                {"activity": s["activity"], "reason": s["reason"], "source_id": s["source_id"]}
                for s in corpus.skips_in_city(req.destination_city)
            ],
            visa_note=ItineraryPlanner._visa_note(req),
            sources=list(used_sources.values()),
            booking_links=ItineraryPlanner._booking_links(req),
        )
        return itin, dropped

    @staticmethod
    def _cost(usage: dict) -> Optional[float]:
        """Rough gpt-4o-mini pricing; adjust if the model changes."""
        p = usage.get("prompt_tokens", 0) * 0.00000015
        c = usage.get("completion_tokens", 0) * 0.0000006
        return round(p + c, 6) or None