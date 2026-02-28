import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Plane, Hotel, Ticket, MapPin } from "lucide-react";

interface ItineraryPanelProps {
  itinerary: any | null;
}

export const ItineraryPanel = ({ itinerary }: ItineraryPanelProps) => {
  if (!itinerary) {
    return (
      <div className="flex items-center justify-center h-full p-8">
        <div className="text-center max-w-md">
          <MapPin className="h-12 w-12 text-muted-foreground mx-auto mb-4" />
          <p className="text-muted-foreground">
            No itinerary yet. Ask me to plan a trip and your structured plan will appear here.
          </p>
        </div>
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
    interests,
    pace,
    hotel_preferences,
    itinerary: days,
  } = itinerary;

  // Extract quick links from Day 1 if available
  const quickLinks = days?.["Day 1"]?.links;

  // Get day entries
  const dayEntries = days ? Object.entries(days) : [];

  return (
    <div className="h-full overflow-y-auto p-8 space-y-6">
      {/* Trip Summary */}
      <Card className="p-6 shadow-card">
        <h2 className="text-2xl font-semibold mb-2">
          {destination_city} • {duration_days} days
        </h2>
        <p className="text-sm text-muted-foreground mb-4">
          From {origin_city} • {start_date}
        </p>
        <div className="flex flex-wrap gap-2">
          {group_type && (
            <Badge variant="secondary" className="capitalize">
              {group_type}
            </Badge>
          )}
          {budget_level && (
            <Badge variant="secondary" className="capitalize">
              {budget_level} budget
            </Badge>
          )}
          {pace && (
            <Badge variant="secondary" className="capitalize">
              {pace} pace
            </Badge>
          )}
          {hotel_preferences && (
            <Badge variant="secondary">{hotel_preferences}</Badge>
          )}
          {interests &&
            interests.map((interest: string, idx: number) => (
              <Badge key={idx} variant="secondary" className="capitalize">
                {interest}
              </Badge>
            ))}
        </div>
      </Card>

      {/* Quick Links */}
      {quickLinks && (
        <Card className="p-6 shadow-card">
          <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <Ticket className="h-5 w-5" />
            Quick links
          </h3>
          <div className="space-y-3">
            {quickLinks.flights && (
              <a
                href={quickLinks.flights}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-3 text-sm hover:text-primary transition-colors"
              >
                <Plane className="h-4 w-4" />
                <span>Search flights</span>
              </a>
            )}
            {quickLinks.hotels && (
              <a
                href={quickLinks.hotels}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-3 text-sm hover:text-primary transition-colors"
              >
                <Hotel className="h-4 w-4" />
                <span>Browse hotels</span>
              </a>
            )}
            {quickLinks.activities && (
              <a
                href={quickLinks.activities}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-3 text-sm hover:text-primary transition-colors"
              >
                <Ticket className="h-4 w-4" />
                <span>View activities & experiences</span>
              </a>
            )}
          </div>
        </Card>
      )}

      {/* Day by Day */}
      {dayEntries.map(([dayLabel, dayData]: [string, any]) => {
        if (!dayData.activities) return null;

        const timeLabels = ["morning", "afternoon", "evening", "flexible"];

        return (
          <Card key={dayLabel} className="p-6 shadow-card">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold">{dayLabel}</h3>
              <span className="text-sm text-muted-foreground">
                {destination_city}
              </span>
            </div>
            <div className="space-y-4">
              {dayData.activities.map((activity: string, idx: number) => (
                <div key={idx} className="flex gap-4">
                  <div className="flex flex-col items-center">
                    <div className="w-2 h-2 rounded-full bg-primary mt-2" />
                    {idx < dayData.activities.length - 1 && (
                      <div className="w-px flex-1 bg-border mt-2" />
                    )}
                  </div>
                  <div className="flex-1 pb-4">
                    <span className="text-xs font-medium text-primary uppercase tracking-wide">
                      {timeLabels[idx] || timeLabels[3]}
                    </span>
                    <p className="text-sm text-foreground mt-1">{activity}</p>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        );
      })}
    </div>
  );
};
