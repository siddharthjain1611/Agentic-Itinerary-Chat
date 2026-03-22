// src/components/itinerary/TripHeader.jsx

import { MapPin, Calendar, Users, Wallet, Footprints } from 'lucide-react';
import { Badge } from '@/components/ui/Badge';

export function TripHeader({ itinerary }) {
  const { trip_summary } = itinerary;
  
  if (!trip_summary) return null;

  const formatDate = (dateStr) => {
    if (!dateStr) return '';
    try {
      const date = new Date(dateStr);
      return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="p-6 border-b border-slate-800">
      {/* Destination */}
      <div className="flex items-center gap-2 mb-3">
        <MapPin className="w-5 h-5 text-indigo-400" />
        <h2 className="text-2xl font-semibold text-slate-100">
          {trip_summary.destination_city || 'Your Trip'}
        </h2>
        {trip_summary.origin_city && (
          <span className="text-slate-500 text-sm">from {trip_summary.origin_city}</span>
        )}
      </div>

      {/* Date & Duration */}
      <div className="flex items-center gap-4 mb-4 text-sm text-slate-400">
        <div className="flex items-center gap-1">
          <Calendar className="w-4 h-4" />
          {trip_summary.start_date && formatDate(trip_summary.start_date)}
        </div>
        {trip_summary.duration_days && (
          <Badge variant="primary">{trip_summary.duration_days} days</Badge>
        )}
      </div>

      {/* Badges */}
      <div className="flex flex-wrap gap-2">
        {trip_summary.group_type && (
          <Badge variant="outline">
            <Users className="w-3 h-3 mr-1" />
            {trip_summary.group_type}
          </Badge>
        )}
        {trip_summary.budget_level && (
          <Badge variant="outline">
            <Wallet className="w-3 h-3 mr-1" />
            {trip_summary.budget_level}
          </Badge>
        )}
        {trip_summary.pace && (
          <Badge variant="outline">
            <Footprints className="w-3 h-3 mr-1" />
            {trip_summary.pace}
          </Badge>
        )}
      </div>

      {/* Interests */}
      {trip_summary.interests && trip_summary.interests.length > 0 && (
        <div className="flex flex-wrap gap-2 mt-3">
          {trip_summary.interests.map((interest, index) => (
            <span
              key={index}
              className="px-2 py-1 text-xs bg-slate-800 text-slate-400 rounded-md"
            >
              {interest}
            </span>
          ))}
        </div>
      )}
    </div>
  );
}