# Setup Guide for Travel Itinerary Planner

## Quick Start

### 1. Get an OpenRouter API Key

1. Visit https://openrouter.ai
2. Sign up or log in
3. Go to your API keys section
4. Create a new API key
5. Copy it to your clipboard

### 2. Configure Environment

```bash
# Copy the example environment file
cp .env.example .env.local

# Edit .env.local and paste your API key
# OPENROUTER_API_KEY=your_key_here
```

### 3. Install Dependencies

```bash
# Frontend
npm install

# Backend
pip install -r requirements.txt
```

### 4. Build Frontend

```bash
npm run build
```

### 5. Start Backend

```bash
python app.py
```

The app will be available at `http://localhost:8000`

## Development Mode

For development with hot-reload:

**Terminal 1:**
```bash
npm run dev
```

**Terminal 2:**
```bash
python app.py
```

Then open `http://localhost:5173`

## Troubleshooting

### API Key Issues
- Ensure `.env.local` exists in the project root
- Check that `OPENROUTER_API_KEY` is set correctly
- Verify the key is active on https://openrouter.ai

### Backend Connection Issues
- Ensure FastAPI is running: `python app.py`
- Check that port 8000 is not in use
- Verify frontend is built: `npm run build`

### Frontend Build Issues
- Clear node_modules: `rm -rf node_modules && npm install`
- Clear dist: `rm -rf dist && npm run build`

## Project Structure

```
.
├── app.py                 # FastAPI backend
├── requirements.txt       # Python dependencies
├── package.json          # Node dependencies
├── src/
│   ├── App.tsx           # Main React component
│   ├── pages/
│   │   └── Index.tsx     # Main page with split panels
│   └── components/
│       ├── ChatPanel.tsx # Chat interface
│       └── ItineraryPanel.tsx # Itinerary display
├── .env.example          # Environment template
└── .env.local            # Local environment (not committed)
```

## API Endpoints

### POST /itinerary-chat
Send a message and get an itinerary response.

**Request:**
```json
{
  "session_id": "optional-uuid",
  "message": "Plan a 3-day trip to Goa"
}
```

**Response:**
```json
{
  "session_id": "uuid",
  "reply": "JSON itinerary or text response"
}
```

## Notes

- Sessions are stored in-memory and lost on server restart
- For production, implement persistent session storage
- The AI system prompt is designed for leisure trips (2-10 days)
- Supports solo, couple, family, and friends group types
