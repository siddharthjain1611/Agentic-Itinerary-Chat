#!/usr/bin/env bash
# Launch the Travel Copilot API + UI.
#
# The optional OPENROUTER_API_KEY enables the LLM conversation layer.
# Without it the app still works: intake falls back to the rule-based
# extractor and itinerary generation is unchanged (it is deterministic
# either way - see evals/RESULTS.md).
set -e
cd "$(dirname "$0")"

if [ -f .env.local ]; then set -a; . ./.env.local; set +a; fi

echo "Travel Copilot -> http://localhost:8000"
echo "  LLM conversation: ${OPENROUTER_API_KEY:+enabled}${OPENROUTER_API_KEY:-disabled (rule-based intake)}"
exec python3 -m uvicorn server.api:app --host 0.0.0.0 --port 8000 "$@"
