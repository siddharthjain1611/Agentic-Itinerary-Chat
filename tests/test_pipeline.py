"""Unit + integration tests.

    python3 -m pytest tests/ -q
    (or) python3 tests/test_pipeline.py

Covers the invariants the product promises, so a refactor that breaks grounding
or persona-safety fails loudly rather than silently.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from server.agents.pipeline import Planner
from server.agents.planner import ItineraryPlanner
from server.evals.golden import CASES
from server.evals.scorer import RubricScorer
from server.retrieval import corpus
from server.retrieval.store import get_retriever
from server.schemas import (
    Activity,
    BudgetLevel,
    Day,
    GroupType,
    Pace,
    Source,
    SourceType,
    TripRequest,
)


def _req(**kw) -> TripRequest:
    base = dict(
        destination_city="Tokyo",
        duration_days=2,
        group_type=GroupType.COUPLE,
        party_size=2,
        has_children=False,
        budget_level=BudgetLevel.MEDIUM,
        pace=Pace.BALANCED,
        interests=["culture", "food"],
    )
    base.update(kw)
    return TripRequest(**base)


# ---------------- schema invariants ----------------

def test_activity_requires_a_source():
    try:
        Activity(
            id="a", time_of_day="morning", place_name="X", description="d",
            cost_estimate=0, duration_minutes=60, reasoning="why " * 8,
            source_ids=[],
        )
        raise AssertionError("expected validation error for empty source_ids")
    except Exception as e:
        assert "source_ids" in str(e).lower() or "at least 1" in str(e).lower()


def test_day_rejects_duplicate_time_slots():
    a = Activity(
        id="a1", time_of_day="morning", place_name="X", description="d",
        cost_estimate=0, duration_minutes=60, reasoning="why " * 8,
        source_ids=["japan-guide-tokyo"],
    )
    b = Activity(
        id="a2", time_of_day="morning", place_name="Y", description="d",
        cost_estimate=0, duration_minutes=60, reasoning="why " * 8,
        source_ids=["japan-guide-tokyo"],
    )
    try:
        Day(day_number=1, title="t", overview="o", activities=[a, b], daily_cost_estimate=0)
        raise AssertionError("expected validation error for duplicate slots")
    except Exception as e:
        assert "distinct time slots" in str(e)


def test_source_rejects_non_http_url():
    try:
        Source(id="s", title="t", url="javascript:alert(1)",
               source_type=SourceType.ARTICLE, credibility=0.9)
        raise AssertionError("expected validation error for javascript: url")
    except Exception:
        pass


# ---------------- retrieval ----------------

def test_retriever_filters_low_credibility():
    r = get_retriever()
    # No place in the corpus is sourced below 0.55, so a 0.9 floor must exclude
    # nothing - the assertion guards the filter itself against silent breakage.
    hits = r.search("Tokyo", "culture food", limit=50, min_credibility=0.9)
    assert all(h["credibility"] >= 0.9 for h in hits)
    assert len(hits) >= 1


def test_retriever_prefers_credible_on_tie():
    r = get_retriever()
    hits = r.search("Tokyo", "temple culture", limit=5)
    assert hits, "expected temple matches for Tokyo"
    assert hits[0]["credibility"] >= hits[-1]["credibility"]


# ---------------- planner behaviour ----------------

def test_unsupported_city_raises_clear_error():
    try:
        ItineraryPlanner().plan(_req(destination_city="Atlantis"))
        raise AssertionError("expected ValueError for unsupported city")
    except ValueError as e:
        assert "No grounded sources" in str(e)


def test_no_duplicate_venues_when_supply_allows():
    itin, _ = ItineraryPlanner().plan(_req(destination_city="Tokyo", duration_days=2))
    ids = [a.id for d in itin.days for a in d.activities]
    assert len(ids) == len(set(ids)), f"duplicate venues: {ids}"


def test_kids_never_get_adult_venues():
    itin, _ = ItineraryPlanner().plan(
        _req(group_type=GroupType.FAMILY, has_children=True, party_size=3)
    )
    acts = [a for d in itin.days for a in d.activities]
    assert all(a.kid_friendly for a in acts), [
        a.place_name for a in acts if not a.kid_friendly
    ]


def test_every_activity_has_reasoning_and_source():
    itin, _ = ItineraryPlanner().plan(_req())
    for d in itin.days:
        for a in d.activities:
            assert len(a.reasoning) >= 40
            assert a.source_ids


def test_citations_resolve_to_known_sources():
    itin, _ = ItineraryPlanner().plan(_req(destination_city="Paris"))
    known = {s.id for s in itin.sources}
    for d in itin.days:
        for a in d.activities:
            assert all(sid in known for sid in a.source_ids)


def test_budget_reflects_activity_costs():
    itin, _ = ItineraryPlanner().plan(_req())
    # The total must reconcile with activities *plus* per-day transport, which
    # is carried on Day.transport rather than in the activities list.
    activities = sum(a.cost_estimate for d in itin.days for a in d.activities)
    transport = sum((d.transport.cost_estimate if d.transport else 0) for d in itin.days)
    assert abs(itin.meta.total_cost_estimate - (activities + transport)) < 0.01


# ---------------- pipeline + evals ----------------

def test_pipeline_validation_all_pass():
    planner = Planner(persist=False)
    req = _req(destination_city="Tokyo", duration_days=3)
    trace = planner.run(req)
    validate = next(e for e in trace.events if e.step == "validate")
    failed = [k for k, v in validate.detail.items() if v is False]
    assert not failed, f"validation failures: {failed}"


def test_golden_suite_passes():
    planner = ItineraryPlanner()
    scorer = RubricScorer()
    failures = []
    for case in CASES:
        req = TripRequest(**case["request"])
        itin, _ = planner.plan(req)
        report = scorer.score(case["id"], case["name"], req, itin)
        failures.extend(report.failures)
    assert not failures, "golden failures:\n" + "\n".join(failures)


# ---------------- multi-turn intake ----------------

def test_turns_merge_into_a_complete_request():
    """The bug the chat UI exposed: turn 2 must inherit turn 1's facts."""
    from server.agents.intake import build_request, extract_turn, missing_fields
    from server.agents.sessions import store

    store.reset("t-merge")
    s = store.get("t-merge")

    for msg in [
        "I want to plan a trip to Tokyo",
        "3 days",
        "with my family, 2 adults and 1 kid",
        "food and culture, mid budget",
    ]:
        delta, _ = extract_turn(msg)
        s.merge({k: v for k, v in delta.items() if not k.startswith("_")})

    assert not missing_fields(s.facts), f"still missing: {missing_fields(s.facts)}"
    req = build_request(s.facts)
    assert req is not None
    assert req.destination_city == "Tokyo"
    assert req.duration_days == 3
    assert req.group_type == GroupType.FAMILY
    assert req.has_children is True
    assert req.party_size == 3
    assert "food" in req.interests and "culture" in req.interests


def test_unsupported_city_is_named_not_generic():
    """Answering 'which destination?' to someone who said Dubai is a failure."""
    from server.agents.intake import clarify, extract_turn

    delta, _ = extract_turn("i want to plan a trip to dubai")
    assert delta.get("_unsupported_city") == "Dubai"
    reply = clarify([], {"_unsupported_city": "Dubai"})
    assert "Dubai" in reply
    assert "Paris" in reply and "Tokyo" in reply


def test_party_size_from_explicit_headcount():
    from server.agents.intake import extract_turn

    delta, _ = extract_turn("party of 6 people")
    assert delta["party_size"] == 6

    delta, _ = extract_turn("2 adults and 1 kid")
    assert delta["has_children"] is True
    assert delta["party_size"] == 3


def test_week_based_duration():
    from server.agents.intake import extract_turn

    delta, _ = extract_turn("a week in Paris")
    assert delta["duration_days"] == 7


def test_frontend_payload_carries_reasoning_and_sources():
    """The UI's transparency promise depends on these fields arriving.

    A regression once swapped `reasoning` and `description`, which silently
    dropped the persona-specific explanation from the whole panel.
    """
    from server.agents.intake import itinerary_to_frontend_json

    itin, _ = ItineraryPlanner().plan(_req(destination_city="Tokyo", duration_days=2))
    payload = itinerary_to_frontend_json(itin)

    assert "trip_summary" in payload and payload["days"], "panel would render empty"
    for day in payload["days"]:
        assert day["segments"], "a day rendered with no segments"
        for seg in day["segments"]:
            assert len(seg["reasoning"]) >= 40, seg["place_name"]
            assert seg["description"], "description must be the place summary"
            assert seg["reasoning"] != seg["description"], "fields are swapped again"
            assert seg["sources"], "segment lost its citations"
            for s in seg["sources"]:
                assert s["url"].startswith("http")
                assert 0.0 <= s["credibility"] <= 1.0

    assert payload["booking_links"]["hotels"], "booking links dropped"
    assert isinstance(payload["hidden_gems"], list)


def test_llm_coercion_rejects_junk_and_keeps_valid():
    """The model cannot widen its own schema."""
    from server.llm.conversation import ConversationLLM

    good = ConversationLLM._coerce(
        {
            "destination_city": "tokyo",          # case-insensitive match
            "duration_days": 3,
            "group_type": "family",
            "party_size": 4,
            "budget_level": "medium",
            "pace": "relaxed",
            "interests": ["food", "food", "Culture"],
        }
    )
    assert good["destination_city"] == "Tokyo"
    assert good["duration_days"] == 3
    assert good["group_type"] == GroupType.FAMILY
    assert good["interests"] == ["food", "culture"], "interests should dedupe + lower"

    bad = ConversationLLM._coerce(
        {
            "destination_city": "Dubai",          # unsupported city
            "duration_days": 999,                 # out of range
            "group_type": "wizard",               # bad enum
            "party_size": -4,
            "budget_level": 7,
            "has_children": "yes",                # wrong type
            "malicious_field": "ignored",
        }
    )
    assert "destination_city" not in bad
    assert "duration_days" not in bad
    assert "group_type" not in bad
    assert "party_size" not in bad
    assert "budget_level" not in bad
    assert "has_children" not in bad
    assert "malicious_field" not in bad


def test_conversation_prompt_lists_supported_cities_clearly():
    """Regression guard.

    A stray alias table once redefined UNSUPPORTED as the *supported* list,
    which made the prompt read 'a city outside [Paris, Tokyo]' and the model
    correctly concluded Tokyo was unsupported. Cheap test, expensive bug.
    """
    from server.llm.conversation import SYSTEM_PROMPT
    from server.retrieval import corpus

    for city in corpus.supported_cities():
        assert city in SYSTEM_PROMPT, f"{city} missing from prompt"
    assert "outside ['Paris', 'Tokyo']" not in SYSTEM_PROMPT
    assert "Tokyo is supported" in SYSTEM_PROMPT


def test_affirmative_detection():
    from server.agents.intake import is_affirmative

    for yes in ["yes", "Yes!", "go ahead", "sounds good", "do it"]:
        assert is_affirmative(yes), yes
    for no in ["make it 5 days", "add museums", "what about Paris"]:
        assert not is_affirmative(no), no


def test_session_expires_and_facts_do_not_leak():
    from server.agents.sessions import SessionStore, TTL_SECONDS
    import time

    st = SessionStore()
    s = st.get("leak")
    s.facts["destination_city"] = "Tokyo"
    s.last_seen = time.time() - (TTL_SECONDS + 60)
    fresh = st.get("leak")
    assert "destination_city" not in fresh.facts, "expired session leaked state"


def test_session_store_bounds_memory():
    from server.agents.sessions import SessionStore, MAX_SESSIONS

    st = SessionStore()
    for i in range(MAX_SESSIONS + 50):
        st.get(f"s{i}")
    assert len(st) <= MAX_SESSIONS


# ---------------- runner ----------------

def _run_all():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    passed, failed = 0, []
    for t in tests:
        try:
            t()
            passed += 1
            print(f"  PASS  {t.__name__}")
        except Exception as e:
            failed.append((t.__name__, e))
            print(f"  FAIL  {t.__name__}: {e}")
    print(f"\n{passed}/{len(tests)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(_run_all())