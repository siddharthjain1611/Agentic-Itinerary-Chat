import React, { useEffect, useState } from "react";
import { parseReply, normalizeItinerary } from "@/utils/parseReply";
import { ItineraryPanel } from "@/components/ItineraryPanel";

type Role = "user" | "assistant";

interface Message {
  role: Role;
  content: string;
}

interface DayDetails {
  activities: string[];
  links?: {
    flights?: string;
    hotels?: string;
    activities?: string;
  };
}

const SESSION_KEY = "itinerary_session_id";

// Backend URL
const API_BASE =
  import.meta.env.VITE_API_BASE_URL?.toString() || "http://localhost:8000";

export const ChatPanel: React.FC = () => {
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        "Hi! Where would you like to go? I'll ask as little as possible and show you where each suggestion comes from.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [itinerary, setItinerary] = useState<any | null>(null);

  // Load session from localStorage
  useEffect(() => {
    const stored = localStorage.getItem(SESSION_KEY);
    if (stored) setSessionId(stored);
  }, []);

  const appendMessage = (msg: Message) => {
    setMessages((prev) => [...prev, msg]);
  };

  const sendMessage = async () => {
    const msg = input.trim();
    if (!msg || loading) return;

    appendMessage({ role: "user", content: msg });
    setInput("");
    setLoading(true);

    try {
      const response = await fetch(`${API_BASE}/itinerary-chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: sessionId,
          message: msg,
        }),
      });

      if (!response.ok) {
        let errorMessage = `Server error (${response.status})`;
        try {
          const errorData = await response.json();
          errorMessage = errorData.detail || errorMessage;
        } catch {
          const text = await response.text();
          errorMessage = text.slice(0, 200) || errorMessage;
        }
        appendMessage({
          role: "assistant",
          content: `❌ Error: ${errorMessage}`,
        });
        setLoading(false);
        return;
      }

      const data = await response.json();

      if (data.session_id && data.session_id !== sessionId) {
        setSessionId(data.session_id);
        localStorage.setItem(SESSION_KEY, data.session_id);
      }

      const reply: string = data.reply ?? "";
      const result = parseReply(reply);
      const normalized =
        result.type === "itinerary" ? normalizeItinerary(result.data) : null;

      if (normalized) {
        setItinerary(normalized);
        appendMessage({
          role: "assistant",
          content: "Here’s your itinerary. Each suggestion has a reason and sources — tap “Why this for you?” on any of them.",
        });
      } else {
        appendMessage({ role: "assistant", content: reply });
      }
    } catch (e) {
      console.error(e);
      const errorMsg = e instanceof Error ? e.message : "Unknown error";
      appendMessage({
        role: "assistant",
        content: `❌ Could not reach the server (${errorMsg}).`,
      });
    } finally {
      setLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const renderItinerary = () => <ItineraryPanel itinerary={itinerary} />;

  return (
    <div className="flex h-full w-full bg-slate-50">
      {/* Chat column */}
      <div className="flex w-full flex-col border-b border-slate-200 lg:w-1/2 lg:border-b-0 lg:border-r">
        <div className="flex-1 space-y-2 overflow-y-auto px-4 py-3">
          {messages.map((m, i) => (
            <div
              key={i}
              className={`flex ${
                m.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <div
                className={`max-w-[80%] rounded-2xl px-3 py-2 text-sm ${
                  m.role === "user"
                    ? "rounded-br-sm bg-rose-500 text-white"
                    : "rounded-bl-sm bg-slate-100 text-slate-900"
                }`}
              >
                {m.content}
              </div>
            </div>
          ))}
        </div>

        <div className="border-t border-slate-200 px-3 py-2">
          <div className="flex items-center gap-2">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              className="h-9 flex-1 rounded-full border border-slate-200 bg-slate-50 px-3 text-sm text-slate-900 outline-none placeholder:text-slate-400 focus:border-rose-400 focus:bg-white focus:ring-2 focus:ring-rose-100"
              placeholder="e.g. 3 days in Tokyo with my family, food and culture, mid budget"
            />
            <button
              onClick={sendMessage}
              disabled={loading}
              className="inline-flex h-9 items-center justify-center rounded-full bg-rose-500 px-4 text-xs font-medium text-white shadow-sm transition hover:bg-rose-600 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loading ? "Thinking…" : "Send"}
            </button>
          </div>
        </div>
      </div>

      {/* Itinerary column */}
      <div className="hidden h-full flex-1 lg:flex">
        {renderItinerary()}
      </div>
    </div>
  );
};
