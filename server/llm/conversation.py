"""LLM conversation layer.

Division of labour, chosen from measured behaviour rather than fashion:

  Conversation (understanding messy natural language)  -> LLM
  Itinerary    (selecting and scheduling venues)       -> deterministic planner

`evals/RESULTS.md` shows the LLM arm scoring *lower* on venue relevance
(-0.067) and inventing citations in every run. It shows nothing about language
understanding - and the regex fallback demonstrably guesses wrong
("next spring" -> 7 days, "4 nights" -> 5 days).

So the LLM does the thing it is measurably good at, and the thing it is
measurably bad at stays deterministic. Grounding is unaffected either way: the
LLM may only return slots and clarification text, never venue facts.

Falls back to `server.agents.intake` when no key is present, so the product
works identically without one - degraded, not broken.
"""

from __future__ import annotations

import json
import os
import re
from typing import Dict, List, Optional, Tuple

from server.retrieval import corpus
from server.schemas import BudgetLevel, GroupType, Pace

ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

VALID_GROUPS = {g.value for g in GroupType}
VALID_BUDGETS = {b.value for b in BudgetLevel}
VALID_PACES = {p.value for p in Pace}

CITIES = corpus.supported_cities()

SYSTEM_PROMPT = f"""You extract travel preferences from a conversation.

You are given KNOWN facts already established, and a NEW user message.
Return only JSON, no commentary.

Output shape:
{{
  "delta": {{                      // ONLY facts stated in the new message
    "destination_city": string,    // must be one of {CITIES}, else omit
    "duration_days": int,
    "group_type": "solo|couple|family|friends",
    "party_size": int,
    "has_children": bool,
    "budget_level": "low|medium|high",
    "pace": "relaxed|balanced|packed",
    "interests": [string],
    "special_occasion": string
  }},
  "unsupported_destination": string,   // city the user wants that we lack data for, else null
  "reply": string                // what to say to the user THIS turn (1-2 sentences)
}}

Critical rules:
- `destination_city` MUST be set when the user names one of the supported
  cities: {CITIES}. Tokyo is supported. Paris is supported.
- Only use `unsupported_destination` for a city that is NOT in that list.
- `delta` contains ONLY what the new message actually states. Do not repeat
  known facts, and do not invent fields the user never mentioned.
- Never guess `duration_days` from vague phrases like "a few days" or "next
  spring". Omit it and ask instead.
- `reply` must ask for at most ONE missing thing, or confirm what you now have.
  Be warm and brief. No bullet lists, no markdown.
"""


class ConversationLLM:
    def __init__(self, model: str = "openai/gpt-4o-mini"):
        self.model = model
        self.api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()

    @property
    def available(self) -> bool:
        return bool(self.api_key)

    def interpret(
        self, message: str, known: Dict[str, object]
    ) -> Tuple[Dict[str, object], Optional[str], str]:
        """Return `(delta, unsupported_destination, reply)`."""
        if not self.available:
            raise RuntimeError("no api key")

        known_clean = {k: v for k, v in known.items() if not k.startswith("_")}
        known_clean = {
            k: (v.value if hasattr(v, "value") else v)
            for k, v in known_clean.items()
        }

        import requests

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
                    {
                        "role": "user",
                        "content": f"KNOWN: {json.dumps(known_clean)}\nNEW: {message}",
                    },
                ],
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
            },
            timeout=30,
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"]

        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            raise RuntimeError("model returned non-JSON")

        delta = self._coerce(data.get("delta") or {})
        unsupported = data.get("unsupported_destination")
        reply = (data.get("reply") or "").strip()
        return delta, unsupported, reply

    @staticmethod
    def _coerce(delta: dict) -> Dict[str, object]:
        """Whitelist and type-check. The model cannot widen its own schema.

        This is the same defensive posture as the itinerary adapter: a model
        returning an unknown field, a bad enum, or a negative duration has
        those fields discarded rather than propagated.
        """
        out: Dict[str, object] = {}

        city = delta.get("destination_city")
        if isinstance(city, str):
            for c in corpus.supported_cities():
                if c.lower() == city.strip().lower():
                    out["destination_city"] = c
                    break

        days = delta.get("duration_days")
        if isinstance(days, (int, float)) and not isinstance(days, bool):
            d = int(days)
            if 1 <= d <= 30:
                out["duration_days"] = d

        g = delta.get("group_type")
        if isinstance(g, str) and g.lower() in VALID_GROUPS:
            out["group_type"] = GroupType(g.lower())

        size = delta.get("party_size")
        if isinstance(size, (int, float)) and not isinstance(size, bool):
            s = int(size)
            if 1 <= s <= 20:
                out["party_size"] = s

        hc = delta.get("has_children")
        if isinstance(hc, bool):
            out["has_children"] = hc

        b = delta.get("budget_level")
        if isinstance(b, str) and b.lower() in VALID_BUDGETS:
            out["budget_level"] = BudgetLevel(b.lower())

        p = delta.get("pace")
        if isinstance(p, str) and p.lower() in VALID_PACES:
            out["pace"] = Pace(p.lower())

        interests = delta.get("interests")
        if isinstance(interests, list):
            clean = [str(i).strip().lower()[:24] for i in interests if isinstance(i, str)]
            seen, uniq = set(), []
            for i in clean:
                if i and i not in seen:
                    seen.add(i)
                    uniq.append(i)
            if uniq:
                out["interests"] = uniq[:8]

        occ = delta.get("special_occasion")
        if isinstance(occ, str) and occ.strip():
            out["special_occasion"] = occ.strip()[:40]

        return out

    def stream_reply(self, message: str, known: Dict[str, object]) -> Tuple[Dict, Optional[str], str]:
        """Alias kept for readability at the call site."""
        return self.interpret(message, known)