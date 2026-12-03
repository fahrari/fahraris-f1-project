# F1 Analytics

A full-stack web app for analyzing F1 race strategy, browsing race stats, and exploring F1 Academy driver accomplishments.

## Setup

### Backend
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

The API runs at http://localhost:8000  
The app runs at http://localhost:5173

## Features
- **Race Stats** — Race results, lap times, driver championship standings (2018–2024)
- **Strategy Analyzer** — Tire stint visualization, pit stop log & analysis
- **F1 Academy** — 2023 & 2024 season standings, driver profiles, highlights
