"""Structured contracts for the travel planning pipeline.

Every LLM output in this system is parsed into one of these models. Nothing
downstream ever consumes raw model text. This is what makes the itinerary
schema guarantees (Section 5.2.2 of the PRD) structural rather than aspirational:
a malformed itinerary cannot be constructed.
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, HttpUrl, field_validator


class GroupType(str, Enum):
    SOLO = "solo"
    COUPLE = "couple"
    FAMILY = "family"
    FRIENDS = "friends"


class Pace(str, Enum):
    RELAXED = "relaxed"
    BALANCED = "balanced"
    PACKED = "packed"


class BudgetLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class SourceType(str, Enum):
    OFFICIAL = "official"
    REVIEW = "review"
    ARTICLE = "article"
    VIDEO = "video"


class Source(BaseModel):
    """A single citation backing a recommendation.

    `credibility` is derived from the corpus, not from the model. The model may
    reference a source by id but cannot invent its score or URL.
    """

    id: str
    title: str
    url: str
    source_type: SourceType
    credibility: float = Field(ge=0.0, le=1.0)
    retrieved_at: Optional[str] = None

    @field_validator("url")
    @classmethod
    def _must_be_http(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError("source url must be http(s)")
        return v


class Activity(BaseModel):
    """One scheduled item within a day.

    Invariants enforced here rather than trusted to the model:
      - `reasoning` is mandatory. A recommendation without a reason is the
        single largest driver of distrust (PRD 4.2, Transparency pillar).
      - `sources` must be non-empty. Grounded recommendations only.
      - `cost_estimate >= 0` for every item.
    """

    id: str
    time_of_day: str = Field(description="morning | afternoon | evening | night")
    place_name: str
    description: str
    cost_estimate: float = Field(ge=0.0)
    duration_minutes: int = Field(ge=15, le=720)
    reasoning: str = Field(min_length=20)
    pros: List[str] = Field(default_factory=list)
    cons: List[str] = Field(default_factory=list)
    tips: List[str] = Field(default_factory=list)
    source_ids: List[str] = Field(min_length=1)
    indoor: bool = Field(
        default=False, description="True if usable in poor weather"
    )
    kid_friendly: bool = False

    @field_validator("time_of_day")
    @classmethod
    def _valid_slot(cls, v: str) -> str:
        allowed = {"morning", "afternoon", "evening", "night"}
        if v.lower() not in allowed:
            raise ValueError(f"time_of_day must be one of {sorted(allowed)}")
        return v.lower()


class Day(BaseModel):
    day_number: int = Field(ge=1)
    title: str
    overview: str
    activities: List[Activity] = Field(min_length=1, max_length=6)
    # Transport is separate from activities on purpose: it spans the whole day
    # rather than occupying a time slot, so modelling it as an activity would
    # both collide with the morning slot and misrepresent the schedule.
    transport: Optional[Activity] = None
    daily_cost_estimate: float = Field(ge=0.0)

    @field_validator("activities")
    @classmethod
    def _unique_times(cls, v: List[Activity]) -> List[Activity]:
        slots = [a.time_of_day for a in v]
        if len(slots) != len(set(slots)):
            raise ValueError("activities within a day must occupy distinct time slots")
        return v


class ItineraryMeta(BaseModel):
    destination_city: str
    origin_city: Optional[str] = None
    start_date: Optional[str] = None
    duration_days: int = Field(ge=1, le=30)
    group_type: GroupType
    party_size: int = Field(ge=1, le=20)
    budget_level: BudgetLevel
    pace: Pace
    interests: List[str] = Field(default_factory=list)
    total_cost_estimate: float = Field(ge=0.0)
    currency: str = "USD"
    generated_at: str


class BookingLinks(BaseModel):
    """Search links. These are *search* URLs, never deep links to a purchase.

    We do not hold inventory, so we never assert availability or price. Keeping
    this a separate object makes that boundary explicit in the type system.
    """

    flights: Optional[str] = None
    hotels: Optional[str] = None
    activities: List[str] = Field(default_factory=list)


class Itinerary(BaseModel):
    """The terminal artifact. Validating against this is the release gate."""

    meta: ItineraryMeta
    days: List[Day]
    hidden_gems: List[str] = Field(default_factory=list)
    must_skip: List[Dict[str, str]] = Field(default_factory=list)
    visa_note: Optional[str] = None
    sources: List[Source] = Field(min_length=1)
    booking_links: BookingLinks = Field(default_factory=BookingLinks)

    @field_validator("days")
    @classmethod
    def _contiguous_days(cls, v: List[Day]) -> List[Day]:
        numbers = [d.day_number for d in v]
        if numbers != list(range(1, len(v) + 1)):
            raise ValueError("day numbers must be contiguous starting at 1")
        return v

    def all_source_ids(self) -> List[str]:
        return sorted({sid for d in self.days for a in d.activities for sid in a.source_ids})


class TripRequest(BaseModel):
    """The validated user specification that drives generation."""

    origin_city: Optional[str] = None
    destination_city: str = Field(min_length=2)
    start_date: Optional[str] = None
    duration_days: int = Field(ge=1, le=30)
    group_type: GroupType
    party_size: int = Field(ge=1, le=20)
    has_children: bool = False
    budget_level: BudgetLevel
    pace: Pace = Pace.BALANCED
    interests: List[str] = Field(default_factory=list)
    dietary: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)

    @property
    def currency_hint(self) -> str:
        return "USD"


class TraceEvent(BaseModel):
    """One step of the pipeline, persisted for evals and debugging."""

    step: str
    detail: Dict[str, object] = Field(default_factory=dict)
    duration_ms: int = 0
    source_ids: List[str] = Field(default_factory=list)
    counts: Dict[str, int] = Field(default_factory=dict)


class Trace(BaseModel):
    request_id: str
    events: List[TraceEvent] = Field(default_factory=list)
    total_cost_usd: float = 0.0
    itinerary: Optional[Itinerary] = None
    warnings: List[str] = Field(default_factory=list)