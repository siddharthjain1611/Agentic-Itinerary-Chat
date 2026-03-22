// src/components/ui/EmptyState.jsx

import { Globe } from 'lucide-react';

export function EmptyState({ title = "Your itinerary will appear here", subtitle = "Once we have your trip details, we'll create a personalized travel plan." }) {
  return (
    <div className="flex flex-col items-center justify-center h-full text-center p-8">
      <div className="w-24 h-24 mb-6 rounded-full bg-slate-800/50 flex items-center justify-center">
        <Globe className="w-12 h-12 text-slate-500" />
      </div>
      <h3 className="text-lg font-semibold text-slate-300 mb-2">{title}</h3>
      <p className="text-sm text-slate-500 max-w-xs">{subtitle}</p>
    </div>
  );
}