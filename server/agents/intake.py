"""Free-text intent extraction for the chat endpoint.

The frontend speaks natural language; `/plan` takes a structured `TripRequest`.
This bridges the two with rules rather than an LLM - deterministic, inspectable,
and instant.

Crucially it returns a *delta*: only the facts stated in this message. The
caller merges deltas across turns (see `sessions.Session.merge`), so "trip to
Tokyo" followed by "3 days with family" produces a complete request without
either message being complete on its own.

Anything not confidently extractable is simply absent. The caller then asks,
rather than guessing - the behaviour the PRD commits to under "ask for
negotiables, don't assume".
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from server.retrieval import corpus
from server.schemas import BudgetLevel, GroupType, Pace, TripRequest

CITY_LOOKUP = {c.lower(): c for c in corpus.supported_cities()}

# Cities people commonly ask for that we have no grounded corpus for. Naming
# them explicitly is more honest than replying "which destination?" to someone
# who just said Dubai.
UNSUPPORTED_HINTS = {
    "dubai", "singapore", "bali", "bangkok", "london", "new york", "rome",
    "barcelona", "amsterdam", "berlin", "sydney", "melbourne", "toronto",
    "vancouver", "los angeles", "san francisco", "chicago", "miami",
    "kuala lumpur", "jakarta", "seoul", "hong kong", "shanghai", "beijing",
    "manila", "hanoi", "delhi", "mumbai", "goa", "istanbul", "cairo",
    "cape town", "nairobi", "marrakech", "lisbon", "porto", "munich", "zurich",
    "vienna", "prague", "budapest", "athens", "krakow", "edinburgh",
    "stockholm", "oslo", "copenhagen", "helsinki", "dublin",
}

_DURATION = re.compile(r"(\d+)\s*(?:-\s*(\d+)\s*)?(?:day|days|d)\b", re.I)
_NIGHTS = re.compile(r"(\d+)\s*(?:-\s*(\d+)\s*)?(?:night|nights)\b", re.I)
# Handles "a week", "one week", "2 weeks", "a couple of weeks".
_WEEK = re.compile(
    r"(?:(\d+)|a|one|couple(?:\s+of)?|a\s+couple\s+of)\s*(?:\+\s*(\d+)\s*)?weeks?\b",
    re.I,
)

_BUDGET_WORDS = {
    "budget": BudgetLevel.LOW,
    "cheap": BudgetLevel.LOW,
    "cheapest": BudgetLevel.LOW,
    "affordable": BudgetLevel.LOW,
    "inexpensive": BudgetLevel.LOW,
    "low": BudgetLevel.LOW,
    "mid": BudgetLevel.MEDIUM,
    "medium": BudgetLevel.MEDIUM,
    "moderate": BudgetLevel.MEDIUM,
    "average": BudgetLevel.MEDIUM,
    "luxury": BudgetLevel.HIGH,
    "high": BudgetLevel.HIGH,
    "premium": BudgetLevel.HIGH,
    "splurge": BudgetLevel.HIGH,
    "expensive": BudgetLevel.HIGH,
}

_PACE_WORDS = {
    "relaxed": Pace.RELAXED,
    "slow": Pace.RELAXED,
    "easy": Pace.RELAXED,
    "leisurely": Pace.RELAXED,
    "laid back": Pace.RELAXED,
    "balanced": Pace.BALANCED,
    "moderate": Pace.BALANCED,
    "packed": Pace.PACKED,
    "busy": Pace.PACKED,
    "full": Pace.PACKED,
    "intense": Pace.PACKED,
    "hectic": Pace.PACKED,
}

_INTEREST_WORDS = {
    "food": "food",
    "street food": "food",
    "eating": "food",
    "restaurant": "food",
    "restaurants": "food",
    "cuisine": "food",
    "culture": "culture",
    "history": "history",
    "historical": "history",
    "museum": "art",
    "museums": "art",
    "art": "art",
    "gallery": "art",
    "architecture": "art",
    "nature": "nature",
    "park": "nature",
    "parks": "nature",
    "hiking": "nature",
    "beach": "nature",
    "shopping": "shopping",
    "shop": "shopping",
    "markets": "shopping",
    "nightlife": "nightlife",
    "bars": "nightlife",
    "clubs": "nightlife",
    "photography": "photography",
    "photo": "photography",
    "photos": "photography",
    "adventure": "adventure",
    "temple": "culture",
    "temples": "culture",
    "shrine": "culture",
    "temples and shrines": "culture",
}

_CHILD_WORDS = {"kid", "kids", "child", "children", "son", "daughter", "toddler", "baby"}
_OCCASION_WORDS = {
    "honeymoon": "honeymoon",
    "anniversary": "anniversary",
    "birthday": "birthday",
    "proposal": "proposal",
    "surprise": "surprise",
}


def extract_turn(text: str) -> Tuple[Dict[str, object], List[str]]:
    """Return `(delta, missing_after_merge_placeholder)`.

    `delta` contains ONLY facts stated in this message. Keys map onto
    `TripRequest` field names so merging is a plain dict update.
    """
    low = text.lower()
    facts: Dict[str, object] = {}
    unknown_city: Optional[str] = None

    # --- destination ---
    for needle, proper in CITY_LOOKUP.items():
        if re.search(rf"\b{re.escape(needle)}\b", low):
            facts["destination_city"] = proper
            break
    else:
        for needle in UNSUPPORTED_HINTS:
            if re.search(rf"\b{re.escape(needle)}\b", low):
                unknown_city = needle.title()
                break

    # --- duration ---
    m = _WEEK.search(text)
    if m:
        digits = m.group(1) or m.group(2)
        weeks = int(digits) if digits else 1
        extra = int(m.group(2)) if (m.group(2) and m.group(1)) else 0
        facts["duration_days"] = weeks * 7 + extra * 7
    else:
        m = _DURATION.search(text)
        if m:
            facts["duration_days"] = int(m.group(1))
        else:
            m = _NIGHTS.search(text)
            if m:
                facts["duration_days"] = int(m.group(1)) + 1

    # --- party composition ---
    group, party_size, has_children = None, None, None
    if re.search(r"\b(family|kids?|children)\b", low):
        group, has_children = GroupType.FAMILY, True
    elif re.search(r"\b(couple|honeymoon|anniversary)\b", low):
        group = GroupType.COUPLE
    elif re.search(r"\b(friends?|group|crew|guys|gals)\b", low):
        group = GroupType.FRIENDS
    elif re.search(r"\b(alone|solo|by myself|myself)\b", low):
        group = GroupType.SOLO

    if any(w in low for w in _CHILD_WORDS):
        group, has_children = GroupType.FAMILY, True

    if group:
        facts["group_type"] = group
        # A family default of 3 is only applied when nothing explicit is said.
        facts.setdefault("party_size", {GroupType.COUPLE: 2, GroupType.FRIENDS: 4,
                                        GroupType.FAMILY: 3, GroupType.SOLO: 1}[group])
    if has_children is not None:
        facts["has_children"] = has_children

    # Explicit headcount, e.g. "4 of us" / "2 adults 1 kid" / "party of 5"
    nums = re.findall(
        r"\b(\d+)\s*(?:people|persons?|adults?|pax|travell?ers?|of us|folks)\b", low
    )
    party_of = re.search(r"\bparty of\s+(\d+)\b", low)
    if party_of:
        nums.append(party_of.group(1))
    kids_match = re.search(r"\b(\d+)\s*kids?\b", low)
    adults_match = re.search(r"\b(\d+)\s*adults?\b", low)
    if kids_match:
        facts["has_children"] = True
        facts["group_type"] = GroupType.FAMILY
        if adults_match:
            facts["party_size"] = int(kids_match.group(1)) + int(adults_match.group(1))
        else:
            facts["party_size"] = int(kids_match.group(1)) + 2
    elif nums:
        facts["party_size"] = max(1, int(nums[0]))
    if adults_match and not kids_match:
        facts["party_size"] = max(1, int(adults_match.group(1)))
        facts["group_type"] = facts.get("group_type", GroupType.FRIENDS)

    # --- budget ---
    for word, level in _BUDGET_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            facts["budget_level"] = level
            break

    # --- pace ---
    for word, level in _PACE_WORDS.items():
        if re.search(rf"\b{re.escape(word)}\b", low):
            facts["pace"] = level
            break

    # --- interests ---
    interests = []
    for word, tag in _INTEREST_WORDS.items():
        if word in low and tag not in interests:
            interests.append(tag)
    if interests:
        facts["interests"] = interests

    # --- occasion ---
    for word, tag in _OCCASION_WORDS.items():
        if word in low:
            facts["special_occasion"] = tag
            break

    if unknown_city:
        facts["_unsupported_city"] = unknown_city

    return facts, []


REQUIRED = ("destination_city", "duration_days")


def missing_fields(facts: Dict[str, object]) -> List[str]:
    return [f for f in REQUIRED if not facts.get(f)]


def build_request(facts: Dict[str, object]) -> Optional[TripRequest]:
    """Merge accumulated facts into a valid `TripRequest`, or None if incomplete."""
    if missing_fields(facts):
        return None
    payload = {
        "destination_city": facts["destination_city"],
        "duration_days": int(facts["duration_days"]),
        "group_type": facts.get("group_type", GroupType.SOLO),
        "party_size": int(facts.get("party_size", 1) or 1),
        "has_children": bool(facts.get("has_children", False)),
        "budget_level": facts.get("budget_level", BudgetLevel.MEDIUM),
        "pace": facts.get("pace", Pace.BALANCED),
        "interests": list(facts.get("interests", [])),
    }
    try:
        return TripRequest(**payload)
    except Exception:
        return None


def confirm_summary(req: TripRequest) -> str:
    """Echo the assembled persona so the user can correct it before we plan.

    Deliberately shown *before* generation: the PRD treats persona confirmation
    as a trust checkpoint, not a formality.
    """
    bits = [f"{req.duration_days} days in {req.destination_city}"]
    who = req.group_type.value
    if req.has_children:
        who += " with kids"
    bits.append(f"{who}, {req.party_size} travellers")
    bits.append(f"{req.budget_level.value} budget, {req.pace.value} pace")
    if req.interests:
        bits.append("interests: " + ", ".join(req.interests[:4]))
    return " · ".join(bits)


def clarify(missing: List[str], facts: Dict[str, object]) -> str:
    """Ask for the single most useful missing field - not a questionnaire."""
    unsupported = facts.get("_unsupported_city")
    if unsupported:
        cities = ", ".join(corpus.supported_cities())
        return (
            f"I don't have grounded sources for {unsupported} yet, so I can't plan it "
            f"reliably rather than guess. Right now I'm covered for {cities} - "
            f"want me to plan one of those?"
        )
    if "destination_city" in missing:
        cities = ", ".join(corpus.supported_cities())
        return f"Where would you like to go? I have grounded coverage for {cities}."
    if "duration_days" in missing:
        return "How many days do you have?"
    return "Tell me a bit more and I'll put a plan together."


def is_affirmative(text: str) -> bool:
    """Detect a yes, so generation only happens after explicit confirmation."""
    return bool(
        re.search(
            r"^\s*(yes|yeah|yep|yup|sure|ok|okay|go ahead|go on|do it|please do|"
            r"confirm|proceed|sounds good|perfect|great|plan it|generate)\b",
            text.strip().lower(),
        )
    )


def itinerary_to_frontend_json(itin) -> dict:
    """Reshape a validated `Itinerary` into the legacy frontend contract.

    The React panel expects `days[].segments[]`. Kept as an explicit adapter so
    the internal schema can evolve without breaking the UI.
    """
    days = []
    for d in itin.days:
        segments = [
            {
                "time_of_day": a.time_of_day,
                "place_name": a.place_name,
                # `reasoning` is the persona-specific explanation (PRD
                # transparency pillar); `description` is the neutral summary of
                # the place itself. They must not be swapped.
                "reasoning": a.reasoning,
                "description": a.description,
                "cost_estimate": a.cost_estimate,
                "pros": a.pros,
                "cons": a.cons,
                "tips": a.tips,
                "duration_minutes": a.duration_minutes,
                "kid_friendly": a.kid_friendly,
                "indoor": a.indoor,
                "sources": [
                    s.model_dump() for s in itin.sources if s.id in a.source_ids
                ],
            }
            for a in d.activities
        ]
        day = {
            "day": d.day_number,
            "title": d.title,
            "overview": d.overview,
            "segments": segments,
            "daily_cost": d.daily_cost_estimate,
        }
        if d.transport:
            day["transport"] = {
                "place_name": d.transport.place_name,
                "description": d.transport.reasoning,
                "cost_estimate": d.transport.cost_estimate,
            }
        days.append(day)

    return {
        "trip_summary": {
            "destination_city": itin.meta.destination_city,
            "origin_city": itin.meta.origin_city,
            "duration_days": itin.meta.duration_days,
            "group_type": itin.meta.group_type.value,
            "party_size": itin.meta.party_size,
            "budget_level": itin.meta.budget_level.value,
            "pace": itin.meta.pace.value,
            "interests": itin.meta.interests,
            "total_cost_estimate": itin.meta.total_cost_estimate,
            "generated_at": itin.meta.generated_at,
        },
        "days": days,
        "hidden_gems": itin.hidden_gems,
        "must_skip": itin.must_skip,
        "visa_note": itin.visa_note,
        "sources": [s.model_dump() for s in itin.sources],
        "booking_links": itin.booking_links.model_dump(),
    }