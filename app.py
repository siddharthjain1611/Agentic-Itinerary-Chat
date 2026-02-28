import os
import uuid
import requests
from typing import Dict, List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# Try to load environment variables from .env.local
try:
    from dotenv import load_dotenv
    load_dotenv(".env.local")
except ImportError:
    pass  # dotenv is optional, environment variables can be set manually

# =========================
# FastAPI + CORS
# =========================

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # OK for dev, tighten in prod
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Base directory (where app.py lives)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Built frontend directory: trip-canvas-planner-main/dist
FRONTEND_DIST = os.path.join(BASE_DIR, "dist")

# =========================
# System prompt for OpenRouter
# =========================

SYSTEM_PROMPT = """
You are an agentic travel itinerary planner.

Goal:
- Ask the user for missing details about their trip.
- Once you have enough information, generate a realistic day-by-day itinerary.
- Also include helpful links for:
  - Flights
  - Hotels
  - Activities / experiences

Scope (for now):
- Leisure trips only.
- Trip length: 2–10 days.
- Output in English.

MANDATORY FIELDS YOU MUST KNOW BEFORE CREATING AN ITINERARY:
- origin_city (for flights; if user says they are already at the destination, set origin_city = null)
- destination_city
- start_date (or at least month + year + approximate start day like “first week of March”)
- duration_days
- group_type: one of ["solo", "couple", "family", "friends"]
- budget_level: one of ["low", "medium", "high"]

OPTIONAL BUT USEFUL FIELDS:
- interests: list of things like ["nature", "nightlife", "food", "shopping", "history", "adventure"]
- pace: one of ["relaxed", "balanced", "packed"]
- hotel_preferences: free text like "near beach", "city center", "quiet area"
- special_constraints: e.g. "elderly parents", "small kids", "no trekking", "vegetarian only"

BEHAVIOUR RULES:
1. If one or more MANDATORY FIELDS are missing:
   - DO NOT generate an itinerary yet.
   - Ask 1–2 very specific follow-up questions.
   - Keep questions short and clear.
   - Use the existing conversation context; do not repeat already-known details.

2. When all mandatory fields are known:
   - Generate a realistic day-by-day itinerary.
   - Avoid too many attractions per day (generally 2–4 main things).
   - Account for travel time and reasonable human energy levels.
   - Respect group_type, budget_level, and interests.

3. FINAL OUTPUT FORMAT WHEN YOU CREATE THE ITINERARY:
   - Respond ONLY with valid JSON (no extra text, no markdown, no commentary).

4. HOW TO BUILD LINKS:
- Flights (Google Flights search):
  "https://www.google.com/search?q=flights+from+{FROM}+to+{TO}+on+{DEPART_DATE}"
- Hotels (Booking.com search):
  "https://www.booking.com/searchresults.html?ss={DESTINATION}&checkin={CHECKIN}&checkout={CHECKOUT}"
- Activities (Viator or Klook):
  "https://www.viator.com/searchResults/all?text={CITY}+activities"
  "https://www.klook.com/en-IN/search/?keyword={CITY}+{KEYWORD}"

5. WHEN YOU ARE STILL ASKING QUESTIONS:
- Do NOT output JSON.
- Just answer in natural language with a short question or two.

6. NEVER:
- Hallucinate exact prices or availability.
- Add text outside the JSON when you say you are outputting the final itinerary.
"""

# =========================
# Stateful session store
# =========================
# NOTE: Sessions are stored in-memory and will be lost on server restart.
# For production, consider using Redis or a database for persistence.

conversations: Dict[str, List[Dict[str, str]]] = {}


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str


class ChatResponse(BaseModel):
    session_id: str
    reply: str


# =========================
# API Routes
# =========================

@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/itinerary-chat", response_model=ChatResponse)
async def itinerary_chat(req: ChatRequest):
    api_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    demo_mode = os.environ.get("DEMO_MODE", "false").lower() == "true"
    
    # Create or reuse session
    session_id = req.session_id
    if not session_id or session_id not in conversations:
        session_id = str(uuid.uuid4())
        conversations[session_id] = []

    # Append user message
    conversations[session_id].append({"role": "user", "content": req.message})

    # Demo mode - return mock itinerary
    if demo_mode or not api_key:
        mock_reply = {
            "trip_summary": {
                "origin_city": "New York",
                "destination_city": "Paris",
                "start_date": "2025-04-01",
                "duration_days": 5,
                "group_type": "couple",
                "budget_level": "medium",
                "interests": ["culture", "food", "history"],
                "pace": "balanced"
            },
            "flights": {
                "needed": True,
                "from": "JFK",
                "to": "CDG",
                "depart_date": "2025-04-01",
                "return_date": "2025-04-06",
                "search_link": "https://www.google.com/search?q=flights+from+JFK+to+CDG+on+2025-04-01"
            },
            "hotels": {
                "checkin": "2025-04-01",
                "checkout": "2025-04-06",
                "budget_level": "medium",
                "area_recommendation": "Marais or Latin Quarter",
                "search_link": "https://www.booking.com/searchresults.html?ss=Paris&checkin=2025-04-01&checkout=2025-04-06"
            },
            "days": [
                {
                    "day": 1,
                    "title": "Arrival & Eiffel Tower",
                    "overview": "Arrive in Paris and explore the iconic Eiffel Tower.",
                    "segments": [
                        {
                            "time_of_day": "morning",
                            "place_name": "Charles de Gaulle Airport",
                            "description": "Arrive and take RER train to city center",
                            "notes": "Takes about 30 minutes"
                        },
                        {
                            "time_of_day": "afternoon",
                            "place_name": "Eiffel Tower",
                            "description": "Visit the iconic Eiffel Tower",
                            "notes": "Book tickets online to skip lines"
                        },
                        {
                            "time_of_day": "evening",
                            "place_name": "Seine River Cruise",
                            "description": "Romantic evening cruise along the Seine",
                            "notes": "Dinner cruises available"
                        }
                    ],
                    "activities_links": [
                        {
                            "label": "Paris tours",
                            "platform": "Viator",
                            "url": "https://www.viator.com/searchResults/all?text=paris+tours"
                        }
                    ]
                }
            ]
        }
        
        reply_text = f"(DEMO MODE) Here's a sample itinerary:\n\n{str(mock_reply)}"
        conversations[session_id].append({"role": "assistant", "content": reply_text})
        return ChatResponse(session_id=session_id, reply=reply_text)

    # Production mode - use OpenRouter API
    # Build messages
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(conversations[session_id])

    payload = {
        "model": "openai/gpt-4o-mini",
        "messages": messages,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8000",
        "X-Title": "Itinerary Planner",
    }

    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=60,
        )
    except requests.exceptions.Timeout:
        raise HTTPException(
            status_code=504,
            detail="OpenRouter API request timed out. Please try again.",
        )
    except requests.exceptions.RequestException as e:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to connect to OpenRouter API: {str(e)}",
        )

    if resp.status_code != 200:
        error_detail = resp.text
        try:
            error_json = resp.json()
            error_detail = error_json.get("error", {}).get("message", error_detail)
        except Exception:
            pass
        raise HTTPException(
            status_code=resp.status_code,
            detail=f"OpenRouter API error: {error_detail}",
        )

    try:
        data = resp.json()
        reply_text = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError) as e:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected OpenRouter response format: {str(e)}",
        )

    conversations[session_id].append({"role": "assistant", "content": reply_text})

    return ChatResponse(session_id=session_id, reply=reply_text)


# =========================
# Frontend Routes (built React app)
# =========================

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    """
    Serve the built React frontend from dist/index.html.
    """
    index_path = os.path.join(FRONTEND_DIST, "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(
            status_code=500,
            detail="dist/index.html not found. Did you run 'npm run build'?",
        )

    with open(index_path, "r", encoding="utf-8") as f:
        html = f.read()

    return HTMLResponse(content=html, status_code=200)


# Serve static assets from Vite build (e.g. /assets/main-xxx.js)
if os.path.isdir(FRONTEND_DIST):
    app.mount(
        "/assets",
        StaticFiles(directory=os.path.join(FRONTEND_DIST, "assets")),
        name="assets",
    )


# =========================
# Run
# =========================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
