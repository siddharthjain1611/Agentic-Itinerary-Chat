// src/components/chat/SuggestionChips.jsx

const suggestions = [
  "Plan a 5-day trip to Tokyo for a couple",
  "Budget solo trip to Bali for 7 days",
  "Family vacation to Paris in July",
  "Weekend getaway from Mumbai",
];

export function SuggestionChips({ onSelect }) {
  return (
    <div className="flex flex-wrap gap-2 p-4">
      <p className="w-full text-xs text-slate-500 mb-1">Try asking:</p>
      {suggestions.map((suggestion, index) => (
        <button
          key={index}
          onClick={() => onSelect(suggestion)}
          className="px-3 py-1.5 text-xs bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-full border border-slate-700 hover:border-slate-600 transition-all duration-200"
        >
          {suggestion}
        </button>
      ))}
    </div>
  );
}