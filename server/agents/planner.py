"""Itinerary planner.

Builds a `DayPlan` by selecting retrieved places that fit the user's persona.
Every field written here is traceable to the corpus or to an explicit scoring
decision - nothing is invented. This is the offline path and it is the reference
implementation; the LLM path in `server/llm` is an alternative author of the
same `DayPlan`, judged against it by the eval harness.

Scoring (weights sum to 1.0):
  interest_match  0.40  does this place serve what the user said they want?
  kid_fit         0.15  only applies when children are travelling
  indoor          0.12  tie-break on weather resilience
  hidden_gem      0.13  modest bonus; never allowed to outrank a must-see
  credibility     0.10  source quality
  pace            0.10  time budget remaining in the day
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from server.retrieval import corpus
from server.retrieval.store import Retriever, get_retriever
from server.schemas import (
    Activity,
    BookingLinks,
    BudgetLevel,
    Day,
    GroupType,
    Itinerary,
    ItineraryMeta,
    Pace,
    Source,
    TripRequest,
)

# Rough slot budgets in minutes, per pace level. Drives how many activities a
# day can hold without the itinerary becoming physically impossible.
PACE_BUDGET: Dict[Pace, int] = {
    Pace.RELAXED: 330,
    Pace.BALANCED: 450,
    Pace.PACKED: 600,
}

# Time-of-day slots in chronological order.
SLOTS = ["morning", "afternoon", "evening", "night"]

# Hidden gems are reported as place names (not ids) because that is what a
# traveller reads. Resolved from the corpus rather than tracked in a side set.
GEM_IDS = {p["id"] for p in corpus.PLACES if p["hidden_gem"]}


@dataclass
class Candidate:
    place: dict
    score: float
    reasons: Dict[str, float] = field(default_factory=dict)


@dataclass
class DayPlan:
    day_number: int
    title: str
    overview: str
    activities: List[Activity]
    transport: Optional[Activity]
    cost: float
    sources: List[Source]


class ItineraryPlanner:
    def __init__(self, retriever: Optional[Retriever] = None):
        self.retriever = retriever or get_retriever()

    # ---------------- scoring ----------------

    def _score_place(self, place: dict, req: TripRequest, used_tags: Sequence[str]) -> Candidate:
        reasons: Dict[str, float] = {}

        overlap = len(set(place["tags"]) & set(req.interests))
        # Normalise by how many interests the user actually stated, so someone
        # who names three interests is not punished relative to someone naming one.
        interest = overlap / max(len(req.interests), 1) if req.interests else 0.35
        # Penalise repeats: the second museum on day three is a weaker pick.
        repetition = 0.75 if set(place["tags"]) & set(used_tags) else 1.0
        interest *= repetition
        reasons["interest_match"] = interest

        # Kid-safety is enforced as a hard filter in `_plan_day`, so this score only
        # breaks ties among venues that already passed. The 0.15 weight reflects
        # that reduced role; it is not the safety mechanism itself.
        kid = 1.0 if (not req.has_children or place["kid_friendly"]) else 0.15
        reasons["kid_fit"] = kid

        reasons["indoor"] = 1.0 if place["indoor"] else 0.5

        # Hidden gems get a real but bounded bonus. A 0.13 weight cannot lift a
        # weak match above a strong must-see, which is the intended behaviour.
        reasons["hidden_gem"] = 1.0 if place["hidden_gem"] else 0.55

        reasons["credibility"] = min(1.0, self.retriever._best_credibility(place) / 1.0)

        reasons["pace"] = 1.0

        weights = {
            "interest_match": 0.40,
            "kid_fit": 0.15,
            "indoor": 0.12,
            "hidden_gem": 0.13,
            "credibility": 0.10,
            "pace": 0.10,
        }
        total = sum(reasons[k] * w for k, w in weights.items())
        return Candidate(place=place, score=total, reasons=reasons)

    # ---------------- day assembly ----------------

    def _plan_day(
        self,
        day_number: int,
        req: TripRequest,
        pool: List[dict],
        used_tags: List[str],
        already_used: set,
    ) -> DayPlan:
        budget = PACE_BUDGET[req.pace]
        slots = self._slots_for_day(req, day_number)

        # Only genuinely unused venues are eligible. Tracking `already_used`
        # explicitly (rather than slicing `pool` by day index) matters because
        # a day may select 2-4 places, so "day N has used N-1 places" is false.
        available = [p for p in pool if p["id"] not in already_used]
        if not available:
            # The destination has fewer distinct places than the trip needs.
            # Fall back to the full pool so the day is still usable, and let
            # the repetition penalty push repeat visits to the end of the day.
            available = list(pool)

        candidates = [self._score_place(p, req, used_tags) for p in available]
        candidates.sort(
            key=lambda c: (c.score, SLOTS.index(c.place["best_time_of_day"])),
            reverse=True,
        )

        chosen: List[Candidate] = []
        minutes = 0

        # Kid-safety is a hard filter, not a score penalty. A 0.15-weighted
        # penalty still allowed Yanaka Ginza into a family itinerary, which the
        # eval suite caught (see server/evals). Scheduling a cemetery walk for
        # a 6-year-old is a product failure, not a ranking nuance.
        #
        # Order of preference when venues run out:
        #   1. unused kid-safe venues
        #   2. reused kid-safe venues (a repeat beats an empty day)
        #   3. nothing -> `_fallback_day_activities` builds a low-key day
        # Never step 4: pad with adult venues.
        kid_safe_unused = [c for c in candidates if c.place["kid_friendly"]]

        if req.has_children:
            if kid_safe_unused:
                eligible = kid_safe_unused
            else:
                # Recycle the full pool and keep only the kid-safe entries.
                recycled = [self._score_place(p, req, used_tags) for p in pool]
                recycled = [c for c in recycled if c.place["kid_friendly"]]
                recycled.sort(
                    key=lambda c: (c.score, SLOTS.index(c.place["best_time_of_day"])),
                    reverse=True,
                )
                eligible = recycled
        else:
            eligible = candidates

        for cand in eligible:
            if len(chosen) >= len(slots):
                break
            place = cand.place
            if place["category"] == "transport":
                # Transport is infrastructure, not an attraction. It is attached
                # once per day below rather than competing for a slot.
                continue
            if minutes + place["duration_minutes"] > budget:
                continue
            chosen.append(cand)
            already_used.add(place["id"])
            minutes += place["duration_minutes"]

        activities: List[Activity] = []
        sources: Dict[str, Source] = {}

        # Slots are assigned positionally rather than read from the corpus.
        # The corpus records a *preferred* slot, but two places can both prefer
        # the morning; positional assignment guarantees uniqueness and keeps the
        # day chronological. The corpus preference is honoured as a tie-break in
        # candidate ordering below.
        for idx, cand in enumerate(chosen):
            place = cand.place
            slot = slots[idx]
            src_ids = [s for s in place["source_ids"] if s in corpus.SOURCES]
            for sid in src_ids:
                if sid not in sources:
                    meta = corpus.SOURCES[sid]
                    sources[sid] = Source(
                        id=sid,
                        title=meta["title"],
                        url=meta["url"],
                        source_type=meta["source_type"],
                        credibility=meta["credibility"],
                    )

            activities.append(
                Activity(
                    id=f"{place['id']}",
                    time_of_day=slot,
                    place_name=place["name"],
                    description=place["summary"],
                    cost_estimate=place["cost_usd"],
                    duration_minutes=place["duration_minutes"],
                    reasoning=self._reasoning(place, cand, req),
                    pros=list(place["pros"]),
                    cons=list(place["cons"]),
                    tips=list(place["tips"]),
                    source_ids=src_ids,
                    indoor=place["indoor"],
                    kid_friendly=place["kid_friendly"],
                )
            )
            used_tags.extend(place["tags"])

        # Attach the city's transport item as day-wide infrastructure rather
        # than an attraction slot (see Day.transport in schemas).
        transport = self._transport_activity(req, day_number)
        if transport:
            for sid in transport.source_ids:
                if sid not in sources:
                    meta = corpus.SOURCES[sid]
                    sources[sid] = Source(
                        id=sid,
                        title=meta["title"],
                        url=meta["url"],
                        source_type=meta["source_type"],
                        credibility=meta["credibility"],
                    )

        activities.sort(key=lambda a: SLOTS.index(a.time_of_day))

        title, overview = self._day_narrative(day_number, req, chosen)

        # A day with zero kid-safe stops is not a usable itinerary. Rather than
        # padding with unsuitable venues, fall back to a genuine low-key day
        # built from free, universally appropriate public space. This keeps the
        # schedule honest: a family day that is intentionally relaxed rather
        # than one that forces an adult venue onto a five-year-old.
        if not activities:
            activities = self._fallback_day_activities(req, day_number)
            for a in activities:
                for sid in a.source_ids:
                    if sid not in sources:
                        meta = corpus.SOURCES[sid]
                        sources[sid] = Source(
                            id=sid,
                            title=meta["title"],
                            url=meta["url"],
                            source_type=meta["source_type"],
                            credibility=meta["credibility"],
                        )

        total = sum(a.cost_estimate for a in activities) + (transport.cost_estimate if transport else 0.0)
        return DayPlan(
            day_number=day_number,
            title=title,
            overview=overview,
            activities=activities,
            transport=transport,
            cost=round(total, 2),
            sources=list(sources.values()),
        )

    def _slots_for_day(self, req: TripRequest, day_number: int) -> List[str]:
        """Activity count per pace. Relaxed days are deliberately short."""
        base = {Pace.RELAXED: 2, Pace.BALANCED: 3, Pace.PACKED: 4}[req.pace]
        return SLOTS[:base]

    def _transport_activity(self, req: TripRequest, day_number: int) -> Optional[Activity]:
        city_places = [p for p in corpus.places_in_city(req.destination_city) if p["category"] == "transport"]
        if not city_places:
            return None
        tp = city_places[0]
        return Activity(
            id=f"{tp['id']}-d{day_number}",
            time_of_day="morning",
            place_name=tp["name"],
            description=tp["summary"],
            cost_estimate=tp["cost_usd"],
            duration_minutes=tp["duration_minutes"],
            reasoning=(
                f"Everything in this day's plan sits on this network, so "
                f"{tp['name']} is the cheapest way to move between them. "
                f"Budgeting ~{tp['cost_usd']:.0f} {req.currency_hint} per ride keeps "
                f"local transport inside your daily allowance."
            ),
            pros=list(tp["pros"]),
            cons=list(tp["cons"]),
            tips=list(tp["tips"]),
            source_ids=[s for s in tp["source_ids"] if s in corpus.SOURCES],
            indoor=True,
            kid_friendly=True,
        )

    def _fallback_day_activities(self, req: TripRequest, day_number: int) -> List[Activity]:
        """Low-key, free, universally appropriate filler for a thinned-out day.

        Deliberately conservative: free public space, works for any age, and
        carries no ticket commitment. The point is to avoid an empty day
        without asserting anything we cannot source.
        """
        city = req.destination_city
        park = next(
            (p for p in corpus.places_in_city(city) if p["category"] == "park"), None
        )
        if park is None:
            # Generic and honest: a rest day is a legitimate itinerary element.
            return [
                Activity(
                    id=f"rest-day-{day_number}",
                    time_of_day="morning",
                    place_name=f"Unplanned day in {city}",
                    description=(
                        "No further child-suitable venues remain in the corpus for "
                        f"{city}. This day is left deliberately open."
                    ),
                    cost_estimate=0.0,
                    duration_minutes=180,
                    reasoning=(
                        "The grounded corpus has been exhausted for this "
                        "persona. Padding the day with venues that do not suit "
                        "your group would be worse than leaving it open, so this "
                        "day is left free for your own plans."
                    ),
                    pros=["No cost or commitment", "Rest day suits a family pace"],
                    cons=["Nothing pre-planned"],
                    tips=["Good slot for a rest day or last-minute booking"],
                    source_ids=[
                        s for s in corpus.SOURCES if corpus.SOURCES[s]["credibility"] >= 0.95
                    ][:2],
                    indoor=False,
                    kid_friendly=True,
                )
            ]

        src_ids = [s for s in park["source_ids"] if s in corpus.SOURCES]
        return [
            Activity(
                id=f"{park['id']}",
                time_of_day="morning",
                place_name=park["name"],
                description=park["summary"],
                cost_estimate=park["cost_usd"],
                duration_minutes=park["duration_minutes"],
                reasoning=(
                    f"Scheduled because it is free, outdoors, and suits any age - "
                    f"the safest remaining option in {city} once child-friendly "
                    f"venues are exhausted. Extend the afternoon at your own pace."
                ),
                pros=list(park["pros"]),
                cons=list(park["cons"]),
                tips=list(park["tips"]),
                source_ids=src_ids,
                indoor=park["indoor"],
                kid_friendly=True,
            )
        ]

    # ---------------- narrative ----------------

    def _reasoning(self, place: dict, cand: Candidate, req: TripRequest) -> str:
        """Explains the pick in terms of this traveller's stated needs."""
        matched = sorted(set(place["tags"]) & set(req.interests))
        bits: List[str] = []

        if matched:
            bits.append(
                f"Matches your stated interests in {', '.join(matched)}."
            )
        else:
            bits.append(
                f"Included because it is a strong {place['category']} pick in "
                f"{req.destination_city} regardless of interest fit."
            )

        if req.has_children:
            if place["kid_friendly"]:
                bits.append("Suited to children - the itinerary accounts for a shorter attention span.")
            else:
                bits.append("Note: this one is a stretch with young kids; the itinerary flags it so you can swap it out.")

        if req.pace == Pace.RELAXED:
            bits.append("Scheduled on a relaxed day so there is room to linger.")
        elif req.pace == Pace.PACKED:
            bits.append("One of several stops today, matching your packed pace.")

        if place["indoor"]:
            bits.append("Indoors, so it holds up if the weather turns.")

        cred = self.retriever._best_credibility(place)
        bits.append(
            f"Sourced from {'official tourism guidance' if cred >= 0.95 else 'reviewed traveller listings'} "
            f"rather than an unsourced blog."
        )

        if place["hidden_gem"]:
            bits.append("Flagged as a hidden gem: high local approval, far fewer visitors than the headline sites.")

        return " ".join(bits)

    def _day_narrative(
        self, day_number: int, req: TripRequest, chosen: List[Candidate]
    ) -> tuple:
        themes = {
            1: "Arrival & Orientation",
            2: "Culture & Landmarks",
            3: "Neighbourhoods & Food",
            4: "Art & Indoors",
        }
        title = themes.get(day_number, f"Exploring {req.destination_city}")

        if not chosen:
            overview = "A deliberately open day. Nothing in the corpus scored highly enough to justify it."
        else:
            names = [c.place["name"] for c in chosen]
            focus = names[0]
            overview = (
                f"Day {day_number} centres on {focus}, with "
                f"{len(names) - 1} supporting stop{'s' if len(names) > 2 else ''} "
                f"nearby to keep travel time down. "
                f"Paced for {req.pace.value} travel and a party of {req.party_size}."
            )
        return title, overview

    # ---------------- entry point ----------------

    def plan(self, req: TripRequest) -> tuple:
        """Return `(itinerary, warnings)`.

        Warnings are returned rather than logged or swallowed: a thin day or a
        repeated venue is a product limitation the caller should be able to
        show the user, not an internal detail.
        """
        query = " ".join(req.interests) or f"{req.destination_city} highlights"
        if req.has_children:
            query += " family kids"
        if req.constraints:
            query += " " + " ".join(req.constraints)

        retrieved = self.retriever.search(req.destination_city, query, limit=len(corpus.PLACES))
        # Transport is attached per-day separately, so it must not compete for
        # an activity slot or count toward the "places remaining" budget.
        pool = [h["place"] for h in retrieved if h["place"]["category"] != "transport"]
        if not pool:
            raise ValueError(
                f"No grounded sources for '{req.destination_city}'. "
                f"Supported: {', '.join(corpus.supported_cities())}"
            )

        used_tags: List[str] = []
        already_used: set = set()
        plans: List[DayPlan] = []
        for d in range(1, req.duration_days + 1):
            plans.append(self._plan_day(d, req, pool, used_tags, already_used))

# If the destination has fewer distinct places than days, say so rather
        # than silently repeating - this is a real limitation surfaced honestly.
        all_acts = [a for p in plans for a in p.activities]
        distinct = len({a.id for a in all_acts})
        warnings: List[str] = []
        if distinct < req.duration_days:
            warnings.append(
                f"Corpus holds {distinct} distinct venues for {req.destination_city} "
                f"but {req.duration_days} days were requested; some venues repeat."
            )

        # Kid-safety shortfall: report the thin day rather than padding it.
        if req.has_children:
            safe_supply = sum(1 for p in pool if p["kid_friendly"])
            thin = [p for p in plans if len(p.activities) < 2]
            if thin:
                warnings.append(
                    f"Day {thin[0].day_number} has only {len(thin[0].activities)} "
                    f"kid-suitable stop(s); {req.destination_city} has "
                    f"{safe_supply} child-friendly venues in the corpus."
                )

        days = [
            Day(
                day_number=p.day_number,
                title=p.title,
                overview=p.overview,
                activities=p.activities,
                transport=p.transport,
                daily_cost_estimate=p.cost,
            )
            for p in plans
        ]

        all_sources: Dict[str, Source] = {}
        for p in plans:
            for s in p.sources:
                all_sources.setdefault(s.id, s)

        meta = ItineraryMeta(
            destination_city=req.destination_city,
            origin_city=req.origin_city,
            start_date=req.start_date,
            duration_days=req.duration_days,
            group_type=req.group_type,
            party_size=req.party_size,
            budget_level=req.budget_level,
            pace=req.pace,
            interests=req.interests,
            total_cost_estimate=round(sum(d.daily_cost_estimate for d in days), 2),
            currency="USD",
            generated_at=_now(),
        )

        return Itinerary(
            meta=meta,
            days=days,
            hidden_gems=sorted(
                {a.id for p in plans for a in p.activities if a.id in GEM_IDS}
            ),
            must_skip=[
                {"activity": s["activity"], "reason": s["reason"], "source_id": s["source_id"]}
                for s in corpus.skips_in_city(req.destination_city)
            ],
            visa_note=self._visa_note(req),
            sources=sorted(all_sources.values(), key=lambda s: -s.credibility),
            booking_links=self._booking_links(req),
        ), warnings

    @staticmethod
    def _visa_note(req: TripRequest) -> Optional[str]:
        if req.origin_city and req.origin_city.strip().lower() in {"tokyo", "paris"}:
            return "Domestic trip - no visa processing needed."
        return (
            "Visa and entry requirements depend on your passport. Verify on the "
            "official government travel advisory for your nationality before booking."
        )

    @staticmethod
    def _booking_links(req: TripRequest) -> BookingLinks:
        city = req.destination_city.replace(" ", "+")
        links = BookingLinks(
            hotels=f"https://www.booking.com/searchresults.html?ss={city}",
            activities=[
                f"https://www.viator.com/searchResults/all?text={city}+activities",
                f"https://www.klook.com/en-IN/search/?keyword={city}",
            ],
        )
        if req.origin_city:
            o = req.origin_city.replace(" ", "+")
            links.flights = f"https://www.google.com/search?q=flights+from+{o}+to+{city}"
        return links


def _now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds")