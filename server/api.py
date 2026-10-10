"""HTTP API.

    uvicorn server.api:app --reload --port 8000

Endpoints
    GET  /health          liveness + corpus stats
    GET  /destinations    cities with grounded coverage
    POST /plan            generate an itinerary from a validated request
    GET  /traces          recent pipeline traces (eval/debugging aid)
    GET  /                the built React frontend, if present
"""

from __future__ import annotations

import json
import os
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from server.agents.pipeline import Planner
from server.retrieval import corpus
from server.schemas import Trace, TripRequest

app = FastAPI(
    title="Travel Copilot API",
    version="1.0.0",
    description=(
        "Grounded itinerary generation. Every recommendation cites a source; "
        "no model is called to invent facts."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

planner = Planner()


@app.get("/health")
def health():
    return {
        "status": "ok",
        "corpus": {
            "cities": corpus.supported_cities(),
            "places": len(corpus.PLACES),
            "sources": len(corpus.SOURCES),
        },
    }


@app.get("/destinations")
def destinations():
    out = []
    for city in corpus.supported_cities():
        places = [p for p in corpus.places_in_city(city) if p["category"] != "transport"]
        out.append(
            {
                "city": city,
                "venues": len(places),
                "kid_friendly": sum(1 for p in places if p["kid_friendly"]),
                "hidden_gems": sum(1 for p in places if p["hidden_gem"]),
                "tags": sorted({t for p in places for t in p["tags"]}),
            }
        )
    return {"destinations": out}


@app.post("/plan", response_model=Trace)
def plan(req: TripRequest):
    try:
        return planner.run(req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"planning failed: {exc}")


@app.get("/traces")
def traces(limit: int = 20):
    from server.agents.pipeline import TRACE_DIR

    path = TRACE_DIR / "runs.jsonl"
    if not path.exists():
        return {"traces": []}
    lines = path.read_text().strip().splitlines()[-limit:]
    return {"traces": [__import__("json").loads(line) for line in lines if line]}


# --- legacy chat contract -------------------------------------------------
# The React panel in src/ predates the structured API and expects
# {session_id, reply}. This adapter runs the same grounded pipeline and
# reshapes the output, so the UI shows real sourced itineraries rather than
# mock data. It is a compatibility shim, not a second code path.

from pydantic import BaseModel  # noqa: E402


class ChatIn(BaseModel):
    session_id: Optional[str] = None
    message: str
    # Set once the user has confirmed the assembled persona.
    confirm: bool = False


@app.post("/itinerary-chat")
def itinerary_chat(body: ChatIn):
    from server.agents.intake import (
        build_request,
        clarify,
        confirm_summary,
        extract_turn,
        is_affirmative,
        itinerary_to_frontend_json,
        missing_fields,
    )
    from server.agents.sessions import store
    from server.llm.conversation import ConversationLLM

    session = store.get(body.session_id)
    llm = ConversationLLM()
    use_llm = llm.available

    reply = ""
    unsupported = None

    if use_llm:
        try:
            delta, unsupported, reply = llm.interpret(body.message, session.facts)
            session.merge(delta)
            source = "llm"
        except Exception as exc:
            # A conversation-layer failure must not break the product.
            use_llm, source = False, "regex-fallback"
            delta, _ = extract_turn(body.message)
            session.merge({k: v for k, v in delta.items() if not k.startswith("_")})
            unsupported = delta.get("_unsupported_city")
    else:
        source = "regex"
        delta, _ = extract_turn(body.message)
        session.merge({k: v for k, v in delta.items() if not k.startswith("_")})
        unsupported = delta.get("_unsupported_city")

    session.facts["_nlu"] = source
    session.messages.append({"role": "user", "content": body.message})

    if unsupported:
        text = reply or clarify([], {"_unsupported_city": unsupported})
        session.messages.append({"role": "assistant", "content": text})
        return {"session_id": session.id, "reply": text, "nlu": source}

    missing = missing_fields(session.facts)
    if missing:
        text = reply or clarify(missing, session.facts)
        session.messages.append({"role": "assistant", "content": text})
        return {"session_id": session.id, "reply": text, "nlu": source}

    req = build_request(session.facts)
    if req is None:
        text = clarify(["destination_city"], session.facts)
        return {"session_id": session.id, "reply": text, "nlu": source}

    # Persona confirmation is a gate, not a formality. The PRD treats it as a
    # trust checkpoint, so generation happens only on an explicit affirmative.
    if not (bool(body.confirm) or is_affirmative(body.message)):
        summary = confirm_summary(req)
        # Prefer the model's own wording, but always append the structured
        # summary: it is the persona checkpoint, and it must be exact rather
        # than paraphrased by a model that may have misread an earlier turn.
        if reply:
            text = f"{reply}\n\nHere's what I've got: {summary}.\n\nShall I plan it?"
        else:
            text = (
                f"Here's what I've got: {summary}.\n\n"
                f"Shall I plan it? Reply 'yes' to generate, or tell me what to change."
            )
        session.facts["_summary_shown"] = True
        session.messages.append({"role": "assistant", "content": text})
        return {
            "session_id": session.id,
            "reply": text,
            "needs_confirmation": True,
            "summary": summary,
            "nlu": source,
        }

    # Generation stays deterministic on purpose - see evals/RESULTS.md.
    trace = planner.run(req)
    payload = itinerary_to_frontend_json(trace.itinerary)
    if trace.warnings:
        payload["warnings"] = trace.warnings

    reply_text = json.dumps(payload)
    session.messages.append({"role": "assistant", "content": "Itinerary generated."})
    # The UI parses `reply` as JSON when it holds an itinerary and renders it as
    # chat text otherwise, so nothing else should be prepended here - doing so
    # breaks JSON.parse and the panel falls back to showing a raw blob.
    return {
        "session_id": session.id,
        "reply": reply_text,
        "itinerary": True,
        "nlu": source,
    }


@app.post("/session/reset")
def session_reset(session_id: str):
    from server.agents.sessions import store

    store.reset(session_id)
    return {"status": "cleared", "active_sessions": len(store)}


# --- static frontend (optional) ---
_DIST = os.path.join(os.path.dirname(os.path.dirname(__file__)), "dist")
if os.path.isdir(_DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(_DIST, "assets")), name="assets")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(_DIST, "index.html"))