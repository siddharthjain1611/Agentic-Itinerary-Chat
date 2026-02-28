import { useState } from "react";
import { ChatPanel } from "@/components/ChatPanel";
import { ItineraryPanel } from "@/components/ItineraryPanel";
import type { NormalizedItinerary } from "@/components/ChatPanel";

const Index = () => {
  const [itinerary, setItinerary] = useState<NormalizedItinerary | null>(null);

  return (
    <div className="h-screen flex flex-col md:flex-row bg-background">
      {/* Chat Panel */}
      <div className="md:w-1/2 h-1/2 md:h-full border-b md:border-b-0 md:border-r border-border">
        <ChatPanel onItineraryUpdate={setItinerary} />
      </div>

      {/* Itinerary Panel */}
      <div className="md:w-1/2 h-1/2 md:h-full">
        <ItineraryPanel itinerary={itinerary} />
      </div>
    </div>
  );
};

export default Index;
