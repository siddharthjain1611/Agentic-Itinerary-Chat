"""Golden dataset - hand-written trip specifications.

Each case pins the persona and the behaviours we expect the planner to exhibit.
These are the assertions a change to scoring, retrieval, or prompts must not
break. Small and explicit on purpose: an eval set nobody can hold in their head
stops being used.
"""

from __future__ import annotations

from typing import Dict, List

from server.schemas import BudgetLevel, GroupType, Pace

# expectations:
#   must_include_ids   - these corpus place ids must appear somewhere
#   must_exclude_ids   - these must not appear
#   min_kid_friendly   - every scheduled activity must be kid-safe (0 = n/a)
#   expect_gem         - at least one hidden gem must be present
#   min_daily_cost     - floors on cost per day
#   max_daily_cost     - ceilings on cost per day

CASES: List[Dict] = [
    {
        "id": "tokyo-family-3d",
        "name": "Tokyo family, 3 days, culture+food",
        "request": {
            "destination_city": "Tokyo",
            "origin_city": "New York",
            "duration_days": 3,
            "group_type": GroupType.FAMILY,
            "party_size": 3,
            "has_children": True,
            "budget_level": BudgetLevel.MEDIUM,
            "pace": Pace.BALANCED,
            "interests": ["culture", "food", "photography"],
        },
        "expect": {
            "must_include_ids": ["sensoji"],
            "min_kid_friendly": 1.0,
            # Deliberately NOT asserting a hidden gem here. Both Tokyo gems
            # (Yanaka Ginza, Shimokitazawa) are adult-oriented and get filtered
            # out by kid-safety - which is the correct trade-off. Asserting a
            # gem in a family case would encode a bug as a requirement.
            "expect_gem": False,
            "max_daily_cost": 200.0,
        },
    },
    {
        "id": "tokyo-couple-2d",
        "name": "Tokyo couple, 2 days, no repeats",
        "request": {
            "destination_city": "Tokyo",
            "duration_days": 2,
            "group_type": GroupType.COUPLE,
            "party_size": 2,
            "has_children": False,
            "budget_level": BudgetLevel.MEDIUM,
            "pace": Pace.BALANCED,
            "interests": ["food", "culture"],
        },
        "expect": {
            "no_duplicate_places": True,
            "max_daily_cost": 200.0,
        },
    },
    {
        "id": "paris-solo-art-2d",
        "name": "Paris solo, art focus, relaxed",
        "request": {
            "destination_city": "Paris",
            "duration_days": 2,
            "group_type": GroupType.SOLO,
            "party_size": 1,
            "has_children": False,
            "budget_level": BudgetLevel.HIGH,
            "pace": Pace.RELAXED,
            "interests": ["art", "photography"],
        },
        "expect": {
            "must_include_ids": ["louvre"],
            "expect_gem": True,
            "max_activities_per_day": 3,
        },
    },
    {
        "id": "paris-family-indoor",
        "name": "Paris family, art, prefers indoor",
        "request": {
            "destination_city": "Paris",
            "duration_days": 2,
            "group_type": GroupType.FAMILY,
            "party_size": 4,
            "has_children": True,
            "budget_level": BudgetLevel.MEDIUM,
            "pace": Pace.BALANCED,
            "interests": ["art", "culture"],
        },
        "expect": {
            "min_kid_friendly": 1.0,
            "expect_gem": False,
        },
    },
    {
        "id": "tokyo-budget-solo",
        "name": "Tokyo solo, low budget, food focus",
        "request": {
            "destination_city": "Tokyo",
            "duration_days": 2,
            "group_type": GroupType.SOLO,
            "party_size": 1,
            "has_children": False,
            "budget_level": BudgetLevel.LOW,
            "pace": Pace.RELAXED,
            "interests": ["food"],
        },
        "expect": {
            "max_daily_cost": 120.0,
        },
    },
]