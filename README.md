# Agentic Itinerary Chat

An **AI-powered Travel Itinerary Planner** that helps users plan trips through conversational chat with an intelligent agent.

## Features

- **Split-panel UI**: Chat interface on the left, itinerary display on the right
- **AI Agent**: Powered by OpenRouter API (GPT-4o-mini) to generate realistic day-by-day itineraries
- **Smart Links**: Automatically generates search links for flights, hotels, and activities
- **Session Management**: Maintains conversation history for iterative trip planning
- **Demo Mode**: Test the UI without an API key using mock data
- **Stateful Conversations**: Remember trip details across multiple messages

## Tech Stack

- **Frontend**: React 18, TypeScript, Vite, shadcn/ui, Tailwind CSS
- **Backend**: FastAPI, Python, OpenRouter API
- **Deployment**: Docker-ready, can be deployed to any cloud platform

## Local Development Setup

### Prerequisites

- Node.js & npm (or bun)
- Python 3.8+
- OpenRouter API key (get one at https://openrouter.ai)

### Step 1: Clone and Install Dependencies

```sh
git clone <YOUR_GIT_URL>
cd <YOUR_PROJECT_NAME>

# Install frontend dependencies
npm i

# Install backend dependencies
pip install fastapi uvicorn requests python-dotenv
```

### Step 2: Configure Environment Variables

Copy the example environment file and add your OpenRouter API key:

```sh
cp .env.example .env.local
```

Edit `.env.local`:

```
# Option 1: Use Demo Mode (no API key needed)
DEMO_MODE=true
OPENROUTER_API_KEY=

# Option 2: Use Real API (requires OpenRouter API key)
DEMO_MODE=false
OPENROUTER_API_KEY=your_openrouter_api_key_here
VITE_API_BASE_URL=http://localhost:8000
```

**Demo Mode** is perfect for testing the UI without an API key. It returns sample itineraries.

**Real Mode** requires an OpenRouter API key from https://openrouter.ai

### Step 3: Build Frontend

```sh
npm run build
```

This creates the `dist/` folder that the backend will serve.

### Step 4: Run Backend

**Option 1: Using startup script (recommended)**

```sh
# macOS/Linux
chmod +x start.sh
./start.sh

# Windows
start.bat
```

**Option 2: Manual startup**

```sh
python app.py
```

The backend will start on `http://localhost:8000` and serve the built frontend.

### Step 5: Open in Browser

Navigate to `http://localhost:8000` and start planning your trip!

## Development Workflow

If you want to work on the frontend with hot-reload:

**Terminal 1 - Frontend dev server:**
```sh
npm run dev
```

**Terminal 2 - Backend:**
```sh
python app.py
```

Then open `http://localhost:5173` (Vite dev server) in your browser.

## How can I edit this code?

**Use your preferred IDE**

Clone this repo and start developing:

```sh
git clone https://github.com/siddharthjain1611/Agentic-Itinerary-Chat.git
cd Agentic-Itinerary-Chat
npm install
python -m pip install -r requirements.txt
```

**Edit a file directly in GitHub**

- Navigate to the desired file(s).
- Click the "Edit" button (pencil icon) at the top right of the file view.
- Make your changes and commit the changes.

**Use GitHub Codespaces**

- Navigate to the main page of your repository.
- Click on the "Code" button (green button) near the top right.
- Select the "Codespaces" tab.
- Click on "New codespace" to launch a new Codespace environment.
- Edit files directly within the Codespace and commit and push your changes once you're done.

## What technologies are used for this project?

This project is built with:

- **Frontend**: Vite, TypeScript, React 18, shadcn-ui, Tailwind CSS
- **Backend**: FastAPI, Python, OpenRouter API
- **Styling**: Tailwind CSS with custom components
- **State Management**: React hooks with TanStack Query
- **Routing**: React Router v6

## Project Structure

```
.
├── app.py                    # FastAPI backend
├── requirements.txt          # Python dependencies
├── package.json             # Node dependencies
├── start.sh / start.bat      # Startup scripts
├── .env.example             # Environment template
├── .env.local               # Local config (not committed)
├── dist/                    # Built frontend
├── src/
│   ├── App.tsx              # Main React component
│   ├── pages/
│   │   ├── Index.tsx        # Main page with split panels
│   │   └── NotFound.tsx     # 404 page
│   └── components/
│       ├── ChatPanel.tsx    # Chat interface & logic
│       ├── ItineraryPanel.tsx # Itinerary display
│       └── ui/              # shadcn/ui components
├── README.md                # This file
├── SETUP.md                 # Detailed setup guide
└── .gitignore              # Git ignore rules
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

### GET /health
Health check endpoint.

**Response:**
```json
{
  "status": "ok"
}
```

## How can I deploy this project?

### Local Deployment

```sh
./start.sh          # macOS/Linux
start.bat           # Windows
```

### Docker Deployment

```dockerfile
FROM python:3.9
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["python", "app.py"]
```

### Cloud Deployment

Deploy to any cloud platform that supports Python and Node.js:
- **Heroku**: `git push heroku main`
- **Railway**: Connect your GitHub repo
- **Render**: Connect your GitHub repo
- **AWS/GCP/Azure**: Use their container services

Set environment variables:
- `OPENROUTER_API_KEY`: Your OpenRouter API key
- `DEMO_MODE`: Set to `false` for production

## Troubleshooting

### Demo Mode vs Real Mode

**Demo Mode** (default):
- No API key needed
- Returns sample itineraries
- Perfect for testing the UI
- Set `DEMO_MODE=true` in `.env.local`

**Real Mode**:
- Requires OpenRouter API key
- Generates real itineraries with AI
- Set `DEMO_MODE=false` and add your API key

### "OPENROUTER_API_KEY not set"
This is normal in demo mode. The app will use mock data instead.

### "Couldn't reach the backend"
Ensure the FastAPI backend is running on port 8000. Run `python app.py` in a terminal.

### "dist/index.html not found"
Run `npm run build` to build the frontend before starting the backend.

## Notes on Session Management

Currently, sessions are stored in-memory and will be lost if the server restarts. For production use, consider implementing persistent storage using Redis or a database.

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is open source and available under the MIT License.

## Support

For issues, questions, or suggestions, please open an issue on GitHub.

## Roadmap

- [ ] Persistent session storage (Redis/Database)
- [ ] User authentication
- [ ] Trip sharing and collaboration
- [ ] Multiple language support
- [ ] Mobile app
- [ ] Integration with booking APIs
- [ ] Advanced filtering and preferences

