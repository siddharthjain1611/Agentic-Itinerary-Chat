# Welcome to your Lovable project

## Project info

**URL**: https://lovable.dev/projects/ddbc9167-6d83-478d-b04e-731bf8eabcde

## What is this project?

This is an **AI-powered Travel Itinerary Planner** that helps users plan trips through conversational chat. The app features:

- **Split-panel UI**: Chat interface on the left, itinerary display on the right
- **AI Agent**: Powered by OpenRouter API (GPT-4o-mini) to generate realistic day-by-day itineraries
- **Smart Links**: Automatically generates search links for flights, hotels, and activities
- **Session Management**: Maintains conversation history for iterative trip planning

## Tech Stack

- **Frontend**: React, TypeScript, Vite, shadcn/ui, Tailwind CSS
- **Backend**: FastAPI, Python, OpenRouter API
- **Deployment**: Lovable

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

**Use Lovable**

Simply visit the [Lovable Project](https://lovable.dev/projects/ddbc9167-6d83-478d-b04e-731bf8eabcde) and start prompting.

Changes made via Lovable will be committed automatically to this repo.

**Use your preferred IDE**

If you want to work locally using your own IDE, you can clone this repo and push changes. Pushed changes will also be reflected in Lovable.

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

- Vite
- TypeScript
- React
- shadcn-ui
- Tailwind CSS
- FastAPI
- OpenRouter API

## How can I deploy this project?

Simply open [Lovable](https://lovable.dev/projects/ddbc9167-6d83-478d-b04e-731bf8eabcde) and click on Share -> Publish.

## Can I connect a custom domain to my Lovable project?

Yes, you can!

To connect a domain, navigate to Project > Settings > Domains and click Connect Domain.

Read more here: [Setting up a custom domain](https://docs.lovable.dev/features/custom-domain#custom-domain)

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
