import React, { useEffect, useMemo, useState } from "react";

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

export interface NormalizedItinerary {
  origin_city?: string;
  destination_city?: string;
  start_date?: string;
  duration_days?: number;
  group_type?: string;
  budget_level?: string;
  interests?: string[];
  pace?: string;
  hotel_preferences?: string;
  itinerary: Record<string, DayDetails>;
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
        "Hi! Tell me about your trip — destination, dates, duration, group type, and budget.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [itinerary, setItinerary] = useState<NormalizedItinerary | null>(null);

  // Load session from localStorage
  useEffect(() => {
    const stored = localStorage.getItem(SESSION_KEY);
    if (stored) setSessionId(stored);
  }, []);

  const sortedDays = useMemo(() => {
    if (!itinerary?.itinerary) return [];
    return Object.entries(itinerary.itinerary).sort(([a], [b]) => {
      const numA = parseInt(a.replace(/\D/g, ""), 10) || 0;
      const numB = parseInt(b.replace(/\D/g, ""), 10) || 0;
      return numA - numB;
    });
  }, [itinerary]);

  const appendMessage = (msg: Message) => {
    setMessages((prev) => [...prev, msg]);
  };

  const tryParseJson = (text: string): any | null => {
    if (!text) return null;

    // Direct attempt
    try {
      return JSON.parse(text);
    } catch {
      // ignore
    }

    // Try extracting JSON block
    const start = text.indexOf("{");
    const end = text.lastIndexOf("}");
    if (start !== -1 && end !== -1 && end > start) {
      const candidate = text.slice(start, end + 1);
      try {
        return JSON.parse(candidate);
      } catch {
        // ignore
      }
    }
    return null;
  };

  /**
   * Normalize different possible JSON shapes into a single format
   * that our UI understands.
   */
  const normalizeItinerary = (raw: any): NormalizedItinerary | null => {
    if (!raw || typeof raw !== "object") return null;

    // Start with a base object for top-level trip fields
    const base: Omit<NormalizedItinerary, "itinerary"> = {
      origin_city:
        raw.origin_city || raw.trip_summary?.origin_city || undefined,
      destination_city:
        raw.destination_city ||
        raw.itinerary?.destination ||
        raw.trip_summary?.destination_city ||
        undefined,
      start_date:
        raw.start_date || raw.trip_summary?.start_date || undefined,
      duration_days:
        raw.duration_days ||
        raw.itinerary?.duration_days ||
        raw.trip_summary?.duration_days ||
        undefined,
      group_type:
        raw.group_type || raw.trip_summary?.group_type || undefined,
      budget_level:
        raw.budget_level || raw.trip_summary?.budget_level || undefined,
      interests:
        raw.interests ||
        raw.trip_summary?.interests ||
        (Array.isArray(raw.interests) ? raw.interests : undefined),
      pace: raw.pace || raw.trip_summary?.pace || undefined,
      hotel_preferences:
        raw.hotel_preferences ||
        raw.trip_summary?.hotel_preferences ||
        undefined,
    };

    const result: NormalizedItinerary = {
      ...base,
      itinerary: {},
    };

    // CASE 1: Your example shape:
    // { origin_city, destination_city, ..., itinerary: { "Day 1": { activities: [...], links: {...} }, ... } }
    if (raw.itinerary && !Array.isArray(raw.itinerary)) {
      const value = raw.itinerary;
      const hasDayKeys = Object.keys(value).some((k) =>
        k.toLowerCase().includes("day")
      );
      const hasDaysArray =
        Array.isArray(value.days) && value.days.length > 0;

      if (hasDayKeys && !hasDaysArray) {
        // direct object-of-days
        for (const [label, details] of Object.entries<any>(value)) {
          if (!details) continue;
          const activities: string[] = Array.isArray(details.activities)
            ? details.activities
            : [];
          const links = details.links || raw.links || {};
          result.itinerary[label] = { activities, links };
        }
        return result;
      }

      // CASE 2: { itinerary: { destination, duration_days, days: [ { day, activities }, ... ] }, links: {...} }
      if (hasDaysArray) {
        const daysArr = value.days as any[];
        const globalLinks = raw.links || {};
        for (const d of daysArr) {
          if (!d) continue;
          const label =
            typeof d.day !== "undefined" ? `Day ${d.day}` : d.label || "Day";
          const activities: string[] = Array.isArray(d.activities)
            ? d.activities
            : [];
          const links = d.links || globalLinks;
          result.itinerary[label] = { activities, links };
        }
        return result;
      }
    }

    // CASE 3: { trip_summary: {...}, days: [...] }
    if (raw.trip_summary && Array.isArray(raw.days)) {
      const daysArr = raw.days as any[];
      const globalFlightLink = raw.flights?.search_link;
      const globalHotelLink = raw.hotels?.search_link;

      for (const d of daysArr) {
        if (!d) continue;
        const label =
          typeof d.day !== "undefined" ? `Day ${d.day}` : d.label || "Day";
        const activities: string[] = [];

        if (Array.isArray(d.activities)) {
          activities.push(...d.activities);
        } else if (Array.isArray(d.segments)) {
          for (const s of d.segments) {
            if (!s) continue;
            const desc =
              s.description ||
              `${s.time_of_day || ""} – ${s.place_name || ""}`.trim();
            if (desc) activities.push(desc);
          }
        }

        const links = {
          flights: globalFlightLink,
          hotels: globalHotelLink,
          activities:
            Array.isArray(d.activities_links) && d.activities_links[0]?.url
              ? d.activities_links[0].url
              : undefined,
        };

        result.itinerary[label] = { activities, links };
      }

      return result;
    }

    // As a fallback, if raw.itinerary is an object-of-days but we didn't detect it above
    if (raw.itinerary && typeof raw.itinerary === "object") {
      for (const [label, details] of Object.entries<any>(raw.itinerary)) {
        if (!details) continue;
        const activities: string[] = Array.isArray(details.activities)
          ? details.activities
          : [];
        const links = details.links || raw.links || {};
        result.itinerary[label] = { activities, links };
      }
      if (Object.keys(result.itinerary).length > 0) return result;
    }

    // As a last resort, if raw itself looks like an object-of-days
    const dayKeys = Object.keys(raw).filter((k) =>
      k.toLowerCase().includes("day")
    );
    if (dayKeys.length > 0) {
      for (const k of dayKeys) {
        const details = raw[k];
        if (!details) continue;
        const activities: string[] = Array.isArray(details.activities)
          ? details.activities
          : [];
        const links = details.links || {};
        result.itinerary[k] = { activities, links };
      }
      if (Object.keys(result.itinerary).length > 0) return result;
    }

    return null;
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
      const parsed = tryParseJson(reply);
      const normalized = parsed ? normalizeItinerary(parsed) : null;

      // For debugging what the model actually returns
      console.log("LLM raw JSON:", parsed);
      console.log("Normalized itinerary:", normalized);

      if (normalized) {
        setItinerary(normalized);
        appendMessage({
          role: "assistant",
          content: "Here’s your itinerary! You can refine it further.",
        });
      } else {
        appendMessage({ role: "assistant", content: reply });
      }
    } catch (e) {
      console.error(e);
      const errorMsg = e instanceof Error ? e.message : "Unknown error";
      appendMessage({
        role: "assistant",
        content: `❌ Connection error: ${errorMsg}. Please ensure FastAPI is running on port 8000.`,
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

  const renderQuickLinks = () => {
    if (!itinerary?.itinerary) return null;

    let flights: string | undefined;
    let hotels: string | undefined;
    let acts: string | undefined;

    for (const [, d] of Object.entries(itinerary.itinerary)) {
      flights ||= d.links?.flights;
      hotels ||= d.links?.hotels;
      acts ||= d.links?.activities;
    }

    if (!flights && !hotels && !acts) return null;

    return (
      <div className="mt-4 rounded-2xl border border-slate-200 bg-slate-50 p-4">
        <div className="mb-2 text-sm font-semibold text-slate-800">
          🔗 Quick links
        </div>

        <div className="space-y-1 text-sm">
          {flights && (
            <div>
              ✈️{" "}
              <a
                href={flights}
                target="_blank"
                rel="noreferrer"
                className="text-rose-500 hover:underline"
              >
                Flights
              </a>
            </div>
          )}
          {hotels && (
            <div>
              🏨{" "}
              <a
                href={hotels}
                target="_blank"
                rel="noreferrer"
                className="text-rose-500 hover:underline"
              >
                Hotels
              </a>
            </div>
          )}
          {acts && (
            <div>
              🎟{" "}
              <a
                href={acts}
                target="_blank"
                rel="noreferrer"
                className="text-rose-500 hover:underline"
              >
                Activities
              </a>
            </div>
          )}
        </div>
      </div>
    );
  };

  const renderItinerary = () => {
    if (!itinerary?.itinerary || Object.keys(itinerary.itinerary).length === 0) {
      return (
        <div className="flex h-full flex-col items-start justify-center px-4 text-sm text-slate-500">
          <p className="font-medium text-slate-700">No itinerary yet</p>
          <p className="mt-1">
            Describe your trip on the left. Once the AI has enough information,
            your plan will appear here.
          </p>
        </div>
      );
    }

    const {
      origin_city,
      destination_city,
      start_date,
      duration_days,
      group_type,
      budget_level,
      hotel_preferences,
      pace,
      interests,
    } = itinerary;

    return (
      <div className="flex h-full flex-col overflow-y-auto px-4 py-3">
        {/* Summary */}
        <div className="rounded-2xl border border-rose-100 bg-rose-50/70 p-4">
          <div className="text-sm font-semibold text-slate-900">
            {destination_city || "Your trip"} ·{" "}
            {duration_days ? `${duration_days} days` : "Flexible duration"}
          </div>
          <div className="mt-1 text-xs text-slate-600">
            {[
              origin_city ? `From ${origin_city}` : null,
              start_date || null,
            ]
              .filter(Boolean)
              .join(" • ")}
          </div>
          <div className="mt-3 flex flex-wrap gap-2 text-xs">
            {group_type && (
              <span className="rounded-full bg-white px-3 py-1 text-slate-700 shadow-sm">
                Group: {group_type}
              </span>
            )}
            {budget_level && (
              <span className="rounded-full bg-white px-3 py-1 text-slate-700 shadow-sm">
                Budget: {budget_level}
              </span>
            )}
            {pace && (
              <span className="rounded-full bg-white px-3 py-1 text-slate-700 shadow-sm">
                Pace: {pace}
              </span>
            )}
            {hotel_preferences && (
              <span className="rounded-full bg-white px-3 py-1 text-slate-700 shadow-sm">
                Stay: {hotel_preferences}
              </span>
            )}
            {Array.isArray(interests) &&
              interests.map((i) => (
                <span
                  key={i}
                  className="rounded-full bg-white px-3 py-1 text-slate-700 shadow-sm"
                >
                  {i}
                </span>
              ))}
          </div>
        </div>

        {renderQuickLinks()}

        {/* Day-by-day */}
        <div className="mt-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-800">
            <span className="text-base">🗓</span>
            <span>Day-by-day plan</span>
          </div>

          <div className="space-y-3">
            {sortedDays.map(([label, day]) => {
              const dayNumber =
                parseInt(label.replace(/\D/g, ""), 10) ||
                (label.toLowerCase().includes("day") ? undefined : undefined);

              return (
                <div
                  key={label}
                  className="rounded-xl border border-slate-100 bg-slate-50 p-3"
                >
                  <div className="flex items-center justify-between text-xs text-slate-600">
                    <span className="font-medium text-slate-800">
                      {label}
                      {destination_city ? ` · ${destination_city}` : ""}
                    </span>
                    {dayNumber && (
                      <span className="rounded-full bg-white px-2 py-0.5 text-[10px] uppercase tracking-wide text-slate-500">
                        Day {dayNumber}
                      </span>
                    )}
                  </div>
                  <div className="mt-2 border-l-2 border-slate-200 pl-3 relative">
                    {day.activities.map((act, idx) => {
                      const labelTime =
                        idx === 0
                          ? "morning"
                          : idx === 1
                          ? "afternoon"
                          : idx === 2
                          ? "evening"
                          : "flexible";
                      return (
                        <div
                          key={idx}
                          className="relative mb-3 last:mb-0 pl-2 text-xs"
                        >
                          <div className="absolute -left-[11px] top-1 h-2 w-2 rounded-full bg-rose-500" />
                          <div className="text-[11px] font-semibold capitalize text-slate-500">
                            {labelTime}
                          </div>
                          <div className="text-slate-800">{act}</div>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    );
  };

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
              placeholder="Ex: Plan a 4-day Goa family trip after Dec 21, medium budget"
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
