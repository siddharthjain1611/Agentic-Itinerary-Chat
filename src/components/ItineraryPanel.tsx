import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import {
  AlertTriangle,
  Baby,
  Check,
  ChevronDown,
  CloudRain,
  ExternalLink,
  Gem,
  MapPin,
  ThumbsDown,
  ThumbsUp,
  Timer,
  Wallet,
  X,
} from "lucide-react";

/** Shapes mirror `server/agents/intake.itinerary_to_frontend_json`. */
interface Source {
  id: string;
  title: string;
  url: string;
  source_type: "official" | "review" | "article" | "video";
  credibility: number;
}

interface Segment {
  time_of_day: string;
  place_name: string;
  /** Persona-specific explanation - the core transparency promise. */
  reasoning: string;
  /** Neutral summary of the place itself. */
  description: string;
  notes: string;
  cost_estimate: number;
  pros: string[];
  cons: string[];
  tips: string[];
  duration_minutes: number;
  kid_friendly: boolean;
  indoor: boolean;
  sources: Source[];
}

interface Day {
  day: number;
  title: string;
  overview: string;
  segments: Segment[];
  daily_cost: number;
  transport?: { place_name: string; description: string; cost_estimate: number };
}

interface Itinerary {
  trip_summary: {
    destination_city: string;
    duration_days: number;
    group_type: string;
    party_size: number;
    budget_level: string;
    pace: string;
    interests: string[];
    total_cost_estimate: number;
  };
  days: Day[];
  hidden_gems: string[];
  must_skip: { activity: string; reason: string; source_id: string }[];
  visa_note?: string;
  sources: Source[];
  booking_links: {
    flights?: string;
    hotels?: string;
    activities: string[];
  };
  warnings?: string[];
}

const SOURCE_LABEL: Record<string, string> = {
  official: "Official",
  review: "Reviews",
  article: "Article",
  video: "Video",
};

function Credibility({ value }: { value: number }) {
  const tone =
    value >= 0.9 ? "text-emerald-600" : value >= 0.7 ? "text-amber-600" : "text-muted-foreground";
  return (
    <span className={`text-[11px] font-medium ${tone}`} title="Source credibility">
      {(value * 100).toFixed(0)}%
    </span>
  );
}

/** One recommendation. Reasoning and sources are the product's core promise,
 *  so they are visible on the card rather than buried behind a click. */
function ActivityCard({ segment }: { segment: Segment }) {
  const [showWhy, setShowWhy] = useState(false);

  return (
    <div className="rounded-lg border bg-card p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-primary">
              {segment.time_of_day}
            </span>
            {segment.kid_friendly && <Baby className="h-3.5 w-3.5 text-sky-600" aria-label="kid friendly" />}
            {segment.indoor && <CloudRain className="h-3.5 w-3.5 text-slate-500" aria-label="indoor" />}
          </div>
          <h4 className="font-semibold mt-1">{segment.place_name}</h4>
          <p className="text-sm text-muted-foreground mt-1">{segment.description}</p>
        </div>
        <div className="text-right shrink-0">
          <div className="font-semibold">
            {segment.cost_estimate > 0 ? `$${segment.cost_estimate.toFixed(0)}` : "Free"}
          </div>
          <div className="text-[11px] text-muted-foreground flex items-center gap-1 justify-end">
            <Timer className="h-3 w-3" />
            {segment.duration_minutes}m
          </div>
        </div>
      </div>

      <button
        onClick={() => setShowWhy((v) => !v)}
        className="mt-3 text-xs font-medium text-primary hover:underline inline-flex items-center gap-1"
        aria-expanded={showWhy}
      >
        Why this for you?
        <ChevronDown className={`h-3 w-3 transition-transform ${showWhy ? "rotate-180" : ""}`} />
      </button>

      {showWhy && (
        <div className="mt-2 space-y-3 text-sm border-l-2 border-primary/30 pl-3">
          <p className="text-muted-foreground">{segment.reasoning ?? segment.notes}</p>

          {(segment.pros.length > 0 || segment.cons.length > 0) && (
            <div className="grid sm:grid-cols-2 gap-3">
              {segment.pros.length > 0 && (
                <div>
                  <div className="text-[11px] font-semibold uppercase tracking-wide text-emerald-600 mb-1 flex items-center gap-1">
                    <ThumbsUp className="h-3 w-3" /> Pros
                  </div>
                  <ul className="space-y-0.5 text-muted-foreground">
                    {segment.pros.map((p) => (
                      <li key={p}>· {p}</li>
                    ))}
                  </ul>
                </div>
              )}
              {segment.cons.length > 0 && (
                <div>
                  <div className="text-[11px] font-semibold uppercase tracking-wide text-amber-600 mb-1 flex items-center gap-1">
                    <ThumbsDown className="h-3 w-3" /> Cons
                  </div>
                  <ul className="space-y-0.5 text-muted-foreground">
                    {segment.cons.map((c) => (
                      <li key={c}>· {c}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {segment.tips.length > 0 && (
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide mb-1">Tips</div>
              <ul className="space-y-0.5 text-muted-foreground">
                {segment.tips.map((t) => (
                  <li key={t}>· {t}</li>
                ))}
              </ul>
            </div>
          )}

          {segment.sources.length > 0 && (
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide mb-1">Sources</div>
              <ul className="space-y-1">
                {segment.sources.map((s) => (
                  <li key={s.id}>
                    <a
                      href={s.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 text-xs text-primary hover:underline"
                    >
                      <ExternalLink className="h-3 w-3 shrink-0" />
                      <span className="underline-offset-2">
                        {SOURCE_LABEL[s.source_type] ?? s.source_type}: {s.title}
                      </span>
                      <Credibility value={s.credibility} />
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export const ItineraryPanel = ({ itinerary }: { itinerary: Itinerary | null }) => {
  if (!itinerary) {
    return (
      <div className="flex h-full items-center justify-center p-10">
        <div className="text-center max-w-sm">
          <MapPin className="mx-auto h-10 w-10 text-muted-foreground/50 mb-3" />
          <h3 className="font-semibold mb-1">Your plan appears here</h3>
          <p className="text-sm text-muted-foreground">
            Tell me where you want to go. Every suggestion comes with a reason and its sources.
          </p>
        </div>
      </div>
    );
  }

  const s = itinerary.trip_summary;

  return (
    <div className="h-full overflow-y-auto">
      {/* Header */}
      <div className="sticky top-0 z-10 border-b bg-background/95 backdrop-blur px-6 py-4">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <h2 className="text-xl font-semibold">
              {s.destination_city} · {s.duration_days} days
            </h2>
            <div className="flex flex-wrap gap-1.5 mt-2">
              <Badge variant="secondary" className="capitalize">
                {s.group_type}
                {s.group_type === "family" ? ` of ${s.party_size}` : ""}
              </Badge>
              <Badge variant="secondary" className="capitalize">
                {s.budget_level} budget
              </Badge>
              <Badge variant="secondary" className="capitalize">
                {s.pace} pace
              </Badge>
              {s.interests.map((i) => (
                <Badge key={i} variant="outline" className="capitalize">
                  {i}
                </Badge>
              ))}
            </div>
          </div>
          <div className="text-right">
            <div className="flex items-center gap-1.5 font-semibold">
              <Wallet className="h-4 w-4 text-muted-foreground" />
              ${s.total_cost_estimate.toFixed(0)}
            </div>
            <div className="text-[11px] text-muted-foreground">
              ${(s.total_cost_estimate / s.duration_days).toFixed(0)}/day · {s.party_size} people
            </div>
          </div>
        </div>
      </div>

      <div className="px-6 py-5 space-y-6">
        {itinerary.warnings?.map((w) => (
          <div
            key={w}
            className="flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900"
          >
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{w}</span>
          </div>
        ))}

        {/* Days */}
        {itinerary.days.map((day) => (
          <div key={day.day}>
            <div className="flex items-baseline justify-between mb-3">
              <h3 className="font-semibold">
                <span className="text-muted-foreground mr-2">Day {day.day}</span>
                {day.title}
              </h3>
              <span className="text-sm text-muted-foreground">${day.daily_cost.toFixed(0)}</span>
            </div>
            <p className="text-sm text-muted-foreground mb-3">{day.overview}</p>
            <div className="space-y-3">
              {day.segments.map((seg, i) => (
                <ActivityCard key={`${day.day}-${i}`} segment={seg} />
              ))}
            </div>
            {day.transport && (
              <div className="mt-3 flex items-start gap-2 rounded-lg bg-muted/50 p-3 text-sm">
                <MapPin className="h-4 w-4 shrink-0 mt-0.5 text-muted-foreground" />
                <div>
                  <span className="font-medium">{day.transport.place_name}</span>
                  <p className="text-muted-foreground text-xs mt-0.5">
                    {day.transport.description}
                  </p>
                </div>
              </div>
            )}
          </div>
        ))}

        {/* Hidden gems */}
        {itinerary.hidden_gems.length > 0 && (
          <Card className="p-4">
            <h3 className="font-semibold mb-2 flex items-center gap-2">
              <Gem className="h-4 w-4 text-emerald-600" /> Hidden gems
            </h3>
            <ul className="text-sm text-muted-foreground space-y-1">
              {itinerary.hidden_gems.map((g) => (
                <li key={g}>· {g}</li>
              ))}
            </ul>
          </Card>
        )}

        {/* What to skip */}
        {itinerary.must_skip.length > 0 && (
          <Card className="p-4">
            <h3 className="font-semibold mb-2 flex items-center gap-2">
              <X className="h-4 w-4 text-amber-600" /> What to skip
            </h3>
            <ul className="space-y-3 text-sm">
              {itinerary.must_skip.map((skip) => (
                <li key={skip.activity}>
                  <div className="font-medium">{skip.activity}</div>
                  <p className="text-muted-foreground text-xs mt-0.5">{skip.reason}</p>
                </li>
              ))}
            </ul>
          </Card>
        )}

        {/* Booking links */}
        {(itinerary.booking_links.hotels || itinerary.booking_links.flights) && (
          <Card className="p-4">
            <h3 className="font-semibold mb-3">Book this trip</h3>
            <div className="flex flex-wrap gap-2">
              {itinerary.booking_links.flights && (
                <a
                  href={itinerary.booking_links.flights}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm px-3 py-1.5 rounded-md border hover:bg-accent"
                >
                  Search flights
                </a>
              )}
              {itinerary.booking_links.hotels && (
                <a
                  href={itinerary.booking_links.hotels}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm px-3 py-1.5 rounded-md border hover:bg-accent"
                >
                  Find hotels
                </a>
              )}
              {itinerary.booking_links.activities.map((u) => (
                <a
                  key={u}
                  href={u}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-sm px-3 py-1.5 rounded-md border hover:bg-accent"
                >
                  Activities
                </a>
              ))}
            </div>
            <p className="text-[11px] text-muted-foreground mt-3">
              Prices and availability are not asserted here — these are search links.
            </p>
          </Card>
        )}

        {itinerary.visa_note && (
          <Card className="p-4 text-sm">
            <div className="flex items-start gap-2">
              <Check className="h-4 w-4 shrink-0 mt-0.5 text-muted-foreground" />
              <p className="text-muted-foreground">{itinerary.visa_note}</p>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
};