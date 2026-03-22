// src/components/chat/MessageBubble.jsx

import { parseReply } from '@/utils/parseReply';
import { MapPin, Calendar, Users, Wallet, ArrowRight } from 'lucide-react';

function ItineraryCard({ data, onViewFull }) {
  const { trip_summary, flights, hotels } = data;
  
  return (
    <div className="bg-slate-800/50 border border-slate-700 rounded-xl p-4 max-w-sm">
      <div className="flex items-center gap-2 mb-3">
        <MapPin className="w-4 h-4 text-indigo-400" />
        <span className="font-semibold text-slate-100">
          {trip_summary?.destination_city || 'Your Trip'}
        </span>
        {trip_summary?.duration_days && (
          <span className="text-xs text-slate-400">• {trip_summary.duration_days} days</span>
        )}
      </div>
      
      <div className="flex flex-wrap gap-2 mb-3">
        {trip_summary?.start_date && (
          <div className="flex items-center gap-1 text-xs text-slate-400">
            <Calendar className="w-3 h-3" />
            {trip_summary.start_date}
          </div>
        )}
        {trip_summary?.group_type && (
          <div className="flex items-center gap-1 text-xs text-slate-400">
            <Users className="w-3 h-3" />
            {trip_summary.group_type}
          </div>
        )}
        {trip_summary?.budget_level && (
          <div className="flex items-center gap-1 text-xs text-slate-400">
            <Wallet className="w-3 h-3" />
            {trip_summary.budget_level}
          </div>
        )}
      </div>

      {flights?.search_link && (
        <a
          href={flights.search_link}
          target="_blank"
          rel="noopener noreferrer"
          className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1"
        >
          🛫 Search Flights
        </a>
      )}
      
      {hotels?.search_link && (
        <a
          href={hotels.search_link}
          target="_blank"
          rel="noopener noreferrer"
          className="ml-3 text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1"
        >
          🏨 Search Hotels
        </a>
      )}

      <button
        onClick={onViewFull}
        className="mt-3 w-full py-2 text-xs font-medium text-indigo-400 hover:text-indigo-300 flex items-center justify-center gap-1 border border-indigo-500/30 hover:border-indigo-500/50 rounded-lg transition-colors"
      >
        View Full Itinerary <ArrowRight className="w-3 h-3" />
      </button>
    </div>
  );
}

export function MessageBubble({ message, onViewItinerary }) {
  const isUser = message.role === 'user';
  
  // Check if this is an itinerary message
  let parsed = null;
  if (!isUser && message.content) {
    parsed = parseReply(message.content);
  }

  const isItinerary = parsed?.type === 'itinerary';

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'}`}>
      <div
        className={`max-w-[80%] px-4 py-3 rounded-2xl ${
          isUser
            ? 'bg-indigo-500 text-white rounded-br-sm'
            : isItinerary
            ? 'bg-transparent'
            : 'bg-slate-800/50 text-slate-100 rounded-bl-sm'
        }`}
      >
        {isItinerary ? (
          <ItineraryCard data={parsed.data} onViewFull={onViewItinerary} />
        ) : (
          <p className="text-sm whitespace-pre-wrap">{message.content}</p>
        )}
      </div>
    </div>
  );
}