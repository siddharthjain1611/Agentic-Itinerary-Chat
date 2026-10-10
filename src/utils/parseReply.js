// src/utils/parseReply.js

/**
 * Reply parsing.
 *
 * The backend returns either a conversational string or a fully-shaped
 * itinerary JSON. There is exactly one itinerary shape now — the one in
 * `server/agents/intake.itinerary_to_frontend_json` — so parsing is a
 * type check, not a rewrite.
 *
 * The previous version reshaped the payload into a legacy format and dropped
 * sources, reasoning, pros/cons and hidden gems in the process, which rendered
 * an empty itinerary panel. Keeping this a pass-through means the UI shows
 * exactly what the server produced.
 */

/** Minimal guard: an itinerary must have a summary and at least one day. */
export function isItinerary(data) {
  return (
    !!data &&
    typeof data === "object" &&
    !!data.trip_summary &&
    Array.isArray(data.days) &&
    data.days.length > 0
  );
}

export function parseReply(replyString) {
  if (!replyString) return { type: "text", content: "" };

  try {
    const parsed = JSON.parse(replyString);
    if (isItinerary(parsed)) {
      return { type: "itinerary", data: parsed };
    }
    return { type: "text", content: replyString };
  } catch {
    return { type: "text", content: replyString };
  }
}

/**
 * Normalisation is now a pass-through with defaults applied, so a partial
 * payload from an older server still renders instead of crashing the panel.
 */
export function normalizeItinerary(data) {
  if (!isItinerary(data)) return null;

  const ts = data.trip_summary ?? {};
  return {
    trip_summary: {
      destination_city: ts.destination_city ?? "",
      origin_city: ts.origin_city ?? null,
      duration_days: ts.duration_days ?? data.days.length,
      group_type: ts.group_type ?? "solo",
      party_size: ts.party_size ?? 1,
      budget_level: ts.budget_level ?? "medium",
      pace: ts.pace ?? "balanced",
      interests: Array.isArray(ts.interests) ? ts.interests : [],
      total_cost_estimate: ts.total_cost_estimate ?? 0,
      generated_at: ts.generated_at ?? null,
    },
    days: (data.days ?? []).map((d, idx) => ({
      day: d.day ?? idx + 1,
      title: d.title ?? "",
      overview: d.overview ?? "",
      daily_cost: d.daily_cost ?? 0,
      transport: d.transport ?? null,
      segments: (d.segments ?? []).map((s, i) => ({
        time_of_day: s.time_of_day ?? "flexible",
        place_name: s.place_name ?? "",
        description: s.description ?? "",
        reasoning: s.reasoning ?? s.notes ?? "",
        cost_estimate: s.cost_estimate ?? 0,
        pros: Array.isArray(s.pros) ? s.pros : [],
        cons: Array.isArray(s.cons) ? s.cons : [],
        tips: Array.isArray(s.tips) ? s.tips : [],
        duration_minutes: s.duration_minutes ?? 0,
        kid_friendly: !!s.kid_friendly,
        indoor: !!s.indoor,
        sources: Array.isArray(s.sources) ? s.sources : [],
        _key: i,
      })),
    })),
    hidden_gems: Array.isArray(data.hidden_gems) ? data.hidden_gems : [],
    must_skip: Array.isArray(data.must_skip) ? data.must_skip : [],
    visa_note: data.visa_note ?? null,
    sources: Array.isArray(data.sources) ? data.sources : [],
    booking_links: {
      flights: data.booking_links?.flights ?? null,
      hotels: data.booking_links?.hotels ?? null,
      activities: Array.isArray(data.booking_links?.activities)
        ? data.booking_links.activities
        : [],
    },
    warnings: Array.isArray(data.warnings) ? data.warnings : [],
  };
}