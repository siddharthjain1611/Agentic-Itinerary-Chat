import os
import uuid
import requests
from typing import Dict, List, Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

# =========================
# HTML Frontend (served at "/")
# =========================

INDEX_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>TripCanvas – Agentic Itinerary Builder</title>
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />

  <style>
    :root {
      --bg: #f7f7f7;
      --accent: #ff385c;
      --accent-soft: #ffe8ed;
      --text-main: #222;
      --text-muted: #717171;
      --card-bg: #fff;
      --border: #e5e5e5;
      --radius-xl: 20px;
      --radius-lg: 14px;
      --shadow: 0 8px 28px rgba(0,0,0,0.05);
      --font: system-ui, -apple-system, BlinkMacSystemFont, "SF Pro Text",
        "Helvetica Neue", Arial, sans-serif;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--bg);
      font-family: var(--font);
      color: var(--text-main);
    }
    header {
      background: white;
      border-bottom: 1px solid var(--border);
      padding: 14px 20px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      position: sticky;
      top: 0;
      z-index: 10;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .brand-logo {
      width: 32px;
      height: 32px;
      border-radius: 50%;
      background: radial-gradient(circle at 30% 30%, #ff7ea3, #ff385c);
    }
    .brand-title {
      font-size: 18px;
      font-weight: 600;
    }
    .layout {
      display: flex;
      gap: 16px;
      padding: 16px;
      max-width: 1200px;
      margin: 0 auto;
    }
    .panel {
      background: white;
      border-radius: var(--radius-xl);
      box-shadow: var(--shadow);
      padding: 16px;
      display: flex;
      flex-direction: column;
      height: calc(100vh - 100px);
    }
    .chat-panel { flex: 1.2; min-width: 0; }
    .itinerary-panel { flex: 1; min-width: 0; overflow-y: auto; }

    .messages {
      flex: 1;
      overflow-y: auto;
      padding-right: 4px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .bubble-row { display: flex; }
    .bubble-row.user { justify-content: flex-end; }
    .bubble-row.assistant { justify-content: flex-start; }
    .bubble {
      max-width: 75%;
      padding: 10px 14px;
      border-radius: 18px;
      font-size: 14px;
      line-height: 1.4;
    }
    .bubble.user {
      background: var(--accent);
      color: white;
      border-bottom-right-radius: 6px;
    }
    .bubble.assistant {
      background: #f2f2f2;
      border-bottom-left-radius: 6px;
    }

    .chat-form {
      display: flex;
      gap: 8px;
      margin-top: 8px;
      border-top: 1px solid var(--border);
      padding-top: 8px;
    }
    .chat-input {
      flex: 1;
      padding: 10px 14px;
      border-radius: 999px;
      border: 1px solid var(--border);
      outline: none;
      font-size: 14px;
    }
    .chat-input:focus {
      border-color: var(--accent);
      box-shadow: 0 0 0 2px var(--accent-soft);
    }
    .chat-button {
      background: var(--accent);
      color: white;
      border: none;
      padding: 0 20px;
      border-radius: 999px;
      font-size: 14px;
      cursor: pointer;
      font-weight: 500;
    }
    .chat-button:disabled { opacity: 0.6; }

    .pill {
      display: inline-block;
      background: var(--accent-soft);
      color: var(--accent);
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 12px;
      margin-bottom: 10px;
      font-weight: 600;
    }
    .itinerary-empty {
      margin-top: 20px;
      font-size: 14px;
      color: var(--text-muted);
    }
    .itinerary-section {
      margin-top: 16px;
      padding-top: 10px;
      border-top: 1px solid var(--border);
    }
    .section-title {
      font-weight: 600;
      margin-bottom: 6px;
    }
    .summary-line {
      font-size: 13px;
      color: var(--text-muted);
      margin-bottom: 6px;
    }
    .chip {
      display: inline-block;
      background: #f5f5f5;
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 12px;
      margin-top: 4px;
      margin-right: 4px;
      color: var(--text-muted);
    }
    .day-card {
      margin-top: 8px;
      padding: 10px;
      background: #fafafa;
      border-radius: var(--radius-lg);
    }
    .day-title {
      font-weight: 600;
      font-size: 14px;
      margin-bottom: 4px;
    }
    .segment {
      font-size: 13px;
      margin-bottom: 4px;
    }
    .segment-notes {
      font-size: 12px;
      color: var(--text-muted);
    }
    .link-item a {
      color: var(--accent);
      text-decoration: none;
      font-size: 12px;
    }
    .link-item a:hover { text-decoration: underline; }

    @media (max-width: 900px) {
      .layout { flex-direction: column; }
      .panel { height: auto; }
    }
  </style>
</head>

<body>
  <header>
    <div class="brand">
      <div class="brand-logo"></div>
      <div class="brand-title">TripCanvas</div>
    </div>
    <div id="session-status" style="color:#777; font-size:14px;"></div>
  </header>

  <div class="layout">
    <!-- CHAT PANEL -->
    <div class="panel chat-panel">
      <div class="messages" id="messages"></div>

      <form id="chat-form" class="chat-form">
        <input
          id="chat-input"
          class="chat-input"
          type="text"
          placeholder="Ex: Plan a 4-day Goa trip for friends, mid budget"
        />
        <button id="chat-send" class="chat-button" type="submit">Send</button>
      </form>
    </div>

    <!-- ITINERARY PANEL -->
    <div class="panel itinerary-panel" id="itinerary-container">
      <div class="pill">How to use</div>
      <div class="itinerary-empty">
        Start by asking for a trip.<br /><br />
        Example:<br />
        <strong>“Plan a 5-day Bali trip for a couple in October, medium budget.”</strong>
      </div>
    </div>
  </div>

  <script>
    const API_URL = "/itinerary-chat"; // same origin as backend
    const SESSION_KEY = "itinerary_session_id";

    const messagesEl = document.getElementById("messages");
    const itineraryEl = document.getElementById("itinerary-container");
    const sessionStatusEl = document.getElementById("session-status");
    const formEl = document.getElementById("chat-form");
    const inputEl = document.getElementById("chat-input");
    const sendBtnEl = document.getElementById("chat-send");

    let sessionId = localStorage.getItem(SESSION_KEY) || null;

    function updateSessionStatus() {
      sessionStatusEl.textContent = sessionId
        ? "Session: " + sessionId.slice(0, 8) + "…"
        : "New session";
    }
    updateSessionStatus();

    function addMessage(role, text) {
      const row = document.createElement("div");
      row.className = "bubble-row " + role;
      const bubble = document.createElement("div");
      bubble.className = "bubble " + role;
      bubble.textContent = text;
      row.appendChild(bubble);
      messagesEl.appendChild(row);
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    function tryParseJson(text) {
      const trimmed = (text || "").trim();
      if (!trimmed.startsWith("{") && !trimmed.startsWith("[")) return null;
      try {
        const parsed = JSON.parse(trimmed);
        return parsed && parsed.trip_summary ? parsed : null;
      } catch {
        return null;
      }
    }

    function renderItinerary(it) {
      itineraryEl.innerHTML = "";

      const wrapper = document.createElement("div");

      const trip = it.trip_summary || {};
      const summary = document.createElement("div");
      summary.className = "summary-line";
      summary.innerHTML = `
        <strong>${trip.origin_city || ""} → ${trip.destination_city || ""}</strong>
        &nbsp;•&nbsp; ${trip.duration_days || ""} days
        &nbsp;•&nbsp; ${trip.group_type || ""}
        &nbsp;•&nbsp; ${trip.budget_level || ""}
      `;
      wrapper.appendChild(summary);

      if (it.flights) {
        const sec = document.createElement("div");
        sec.className = "itinerary-section";
        sec.innerHTML = `<div class="section-title">✈️ Flights</div>`;
        sec.innerHTML += `<div class="summary-line">
          ${it.flights.from || ""} → ${it.flights.to || ""} &nbsp;
          ${it.flights.depart_date || ""} – ${it.flights.return_date || ""}
        </div>`;
        if (it.flights.search_link) {
          sec.innerHTML += `
            <div class="link-item">
              <a href="${it.flights.search_link}" target="_blank">Search flights</a>
            </div>
          `;
        }
        wrapper.appendChild(sec);
      }

      if (it.hotels) {
        const sec = document.createElement("div");
        sec.className = "itinerary-section";
        sec.innerHTML = `<div class="section-title">🏨 Stay</div>`;
        sec.innerHTML += `<div class="summary-line">
            Check-in: ${it.hotels.checkin || ""} |
            Check-out: ${it.hotels.checkout || ""} |
            Area: ${it.hotels.area_recommendation || ""}
        </div>`;
        if (it.hotels.search_link) {
          sec.innerHTML += `
            <div class="link-item">
              <a href="${it.hotels.search_link}" target="_blank">Browse hotels</a>
            </div>
          `;
        }
        wrapper.appendChild(sec);
      }

      if (Array.isArray(it.days)) {
        const sec = document.createElement("div");
        sec.className = "itinerary-section";
        sec.innerHTML = `<div class="section-title">🗓 Day-by-day</div>`;

        it.days.forEach((d) => {
          const card = document.createElement("div");
          card.className = "day-card";
          card.innerHTML = `
            <div class="day-title">Day ${d.day}: ${d.title || ""}</div>
            <div class="segment-notes">${d.overview || ""}</div>
          `;
          (d.segments || []).forEach((s) => {
            card.innerHTML += `
              <div class="segment">
                <strong>${s.time_of_day}</strong> – ${s.place_name}: ${s.description}
              </div>
            `;
          });
          if (Array.isArray(d.activities_links)) {
            d.activities_links.forEach((l) => {
              card.innerHTML += `
                <div class="link-item">
                  <a href="${l.url}" target="_blank">${l.label} (${l.platform})</a>
                </div>
              `;
            });
          }
          sec.appendChild(card);
        });

        wrapper.appendChild(sec);
      }

      itineraryEl.appendChild(wrapper);
    }

    async function sendMessage(text) {
      if (!text.trim()) return;

      addMessage("user", text);
      inputEl.value = "";
      sendBtnEl.disabled = true;
      sendBtnEl.textContent = "Thinking…";

      try {
        const res = await fetch(API_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            session_id: sessionId,
            message: text,
          }),
        });

        if (!res.ok) {
          const err = await res.text();
          addMessage("assistant", "Error: " + err.slice(0, 200));
          return;
        }

        const data = await res.json();

        if (data.session_id && data.session_id !== sessionId) {
          sessionId = data.session_id;
          localStorage.setItem(SESSION_KEY, sessionId);
          updateSessionStatus();
        }

        const reply = data.reply || "";
        const parsed = tryParseJson(reply);

        if (parsed) {
          addMessage("assistant", "Here’s your itinerary:");
          renderItinerary(parsed);
        } else {
          addMessage("assistant", reply);
        }
      } catch (e) {
        console.error(e);
        addMessage("assistant", "Unable to reach the server. Is it running?");
      } finally {
        sendBtnEl.disabled = false;
        sendBtnEl.textContent = "Send";
      }
    }

    formEl.addEventListener("submit", (e) => {
      e.preventDefault();
      sendMessage(inputEl.value);
    });

    addMessage(
      "assistant",
      "Hi! Tell me about your trip — where, when, how many days, who you're traveling with, and budget."
    );
  </script>
</body>
</html>
"""

# =========================
# FastAPI + CORS
# =========================

app = FastAPI()

# Same-origin now, but CORS doesn't hurt
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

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

conversations: Dict[str, List[Dict[str, str]]] = {}


class ChatRequest(BaseModel):
    session_id: Optional[str] = None
    message: str


class ChatResponse(BaseModel):
    session_id: str
    reply: str


# =========================
# Routes
# =========================

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    return HTMLResponse(INDEX_HTML)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/itinerary-chat", response_model=ChatResponse)
async def itinerary_chat(req: ChatRequest):
    api_key = os.environ.get("OPENROUTER_API_KEY")
    if not api_key:
        raise HTTPException(status_code=500, detail="OPENROUTER_API_KEY not set")

    session_id = req.session_id
    if not session_id or session_id not in conversations:
        session_id = str(uuid.uuid4())
        conversations[session_id] = []

    conversations[session_id].append({"role": "user", "content": req.message})

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(conversations[session_id])

    payload = {
        "model": "openai/gpt-4o-mini",  # change to whatever OpenRouter model you like
        "messages": messages,
    }

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8000",
        "X-Title": "Itinerary Agent Stateful",
    }

    try:
        resp = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=60,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error calling OpenRouter: {e}")

    if resp.status_code != 200:
        raise HTTPException(
            status_code=resp.status_code,
            detail=f"OpenRouter error: {resp.text}",
        )

    data = resp.json()
    try:
        reply_text = data["choices"][0]["message"]["content"]
    except Exception:
        raise HTTPException(
            status_code=500,
            detail=f"Unexpected OpenRouter response format: {data}",
        )

    conversations[session_id].append({"role": "assistant", "content": reply_text})

    return ChatResponse(session_id=session_id, reply=reply_text)


# =========================
# Auto-open browser on run
# =========================

if __name__ == "__main__":
    import uvicorn
    import webbrowser
    import threading
    import time

    def open_browser():
        time.sleep(1)
        webbrowser.open("http://127.0.0.1:8000")

    threading.Thread(target=open_browser, daemon=True).start()

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=False)
