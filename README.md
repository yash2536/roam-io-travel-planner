# Roam.io — AI-Powered Smart Travel Planner

A full-stack college project built with React, FastAPI, SQLite, Groq AI, OpenStreetMap, Open-Meteo and ReportLab.

## Features
- Responsive travel planning form with budget, destination, duration, travellers and preferences.
- AI itinerary generation using Groq (with a deterministic fallback when no key is configured).
- Day-by-day schedule, estimated expenses, accommodation and transport suggestions, food recommendations and travel tips.
- Budget breakdown chart.
- OpenStreetMap destination map (destination marker/geocoding).
- Live weather alerts from Open-Meteo, including rain, thunderstorm, strong-wind and high-temperature warnings with indoor alternatives.
- Real named attractions near the destination from OpenStreetMap / Overpass API, with categories and map links.
- Save, open and delete trips using SQLite.
- Export itinerary to PDF.
- Share a copied trip summary.
- ## 🌐 Live Demo

**Live Website:** https://roam-io-travel-planner-4jau0imte.vercel.app/

**GitHub Source Code:** https://github.com/yash2536/roam-io-travel-planner

**Backend API Documentation:** https://roam-io-travel-planner.onrender.com/docs

## Project structure
```
ai-smart-travel-planner/
  backend/
    app/
      main.py
      planner.py
      database.py
      models.py
      schemas.py
    requirements.txt
    .env.example
  frontend/
    src/
      App.jsx
      main.jsx
      styles.css
    package.json
    index.html
    .env.example
```

## 1. Run the backend
Open a terminal:
```bash
cd backend
python -m venv venv
```
Activate it:
- macOS/Linux: `source venv/bin/activate`
- Windows: `venv\\Scripts\\activate`

Install dependencies:
```bash
pip install -r requirements.txt
```
Create `.env` from `.env.example` and optionally add your Groq key:
```env
GROQ_API_KEY=your_real_groq_api_key
GROQ_MODEL=llama-3.3-70b-versatile
DATABASE_URL=sqlite:///./travel_planner.db
FRONTEND_ORIGIN=http://localhost:5173
```
Start the API:
```bash
uvicorn app.main:app --reload --port 8000
```
API docs: http://127.0.0.1:8000/docs

## 2. Run the frontend
Open a second terminal:
```bash
cd frontend
npm install
```
Create `.env` from `.env.example`:
```env
VITE_API_URL=http://localhost:8000
```
Start React:
```bash
npm run dev
```
Open http://localhost:5173

## 3. Groq API key
Get a key from https://console.groq.com/ and place it ONLY in `backend/.env`.
Never put secret API keys in frontend variables such as `VITE_GROQ_API_KEY`.

If no Groq key is configured, the backend generates a basic rule-based itinerary. AI generation requires internet access and a valid Groq key.

## 4. Important limitations
- Budget numbers are planning estimates, not confirmed fares or hotel rates.
- Hotel suggestions are guidance, not live inventory or availability.
- Transport schedules and ticket prices are not fetched.
- Weather is retrieved from Open-Meteo and forecast coverage depends on the API.
- Attraction listings are based on OpenStreetMap community data; coverage varies by destination. Confirm opening hours, entry rules and safety locally. The map currently geocodes and marks the destination; attraction cards link to their OpenStreetMap locations.
- Saved trips use local SQLite storage; this starter has no user accounts or cloud sync.
- Nominatim usage is subject to OpenStreetMap usage policy.

## 5. Deployment notes
Deploy the backend and frontend separately. Set `FRONTEND_ORIGIN` to your deployed frontend URL, configure `VITE_API_URL` to your deployed backend URL, and store `GROQ_API_KEY` as a private backend environment variable. For production multi-user deployments, use PostgreSQL and add authentication, rate limiting, logging and database migrations.
