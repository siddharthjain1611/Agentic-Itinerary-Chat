#!/bin/bash

# Travel Itinerary Planner - Startup Script

echo "🚀 Starting Travel Itinerary Planner..."
echo ""

# Check if .env.local exists
if [ ! -f .env.local ]; then
    echo "⚠️  .env.local not found!"
    echo "Creating .env.local from .env.example..."
    cp .env.example .env.local
    echo ""
    echo "❌ Please edit .env.local and add your OPENROUTER_API_KEY"
    echo "Get one at: https://openrouter.ai"
    exit 1
fi

# Check if OPENROUTER_API_KEY is set
if ! grep -q "OPENROUTER_API_KEY=" .env.local || grep "OPENROUTER_API_KEY=$" .env.local > /dev/null; then
    echo "❌ OPENROUTER_API_KEY is not set in .env.local"
    echo "Please add your API key to .env.local"
    exit 1
fi

# Check if dist folder exists
if [ ! -d "dist" ]; then
    echo "📦 Building frontend..."
    npm run build
    if [ $? -ne 0 ]; then
        echo "❌ Frontend build failed"
        exit 1
    fi
fi

echo "✅ All checks passed!"
echo ""
echo "🌐 Starting backend on http://localhost:8000"
echo ""

python3 app.py
