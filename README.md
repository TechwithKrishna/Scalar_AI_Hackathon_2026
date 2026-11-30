# CivicSathi AI

**From civic problems to accountable action.**

CivicSathi AI is a civic issue reporting MVP. Citizens can submit public-infrastructure complaints, attach photo evidence, capture coordinates, receive a demo AI-assisted category suggestion, and track a ticket. The admin demo view can update complaint statuses.

## Features
- Citizen complaint submission with image upload
- AI-assisted issue suggestion endpoint (currently deterministic demo mode)
- Hindi/English complaint language field
- Location capture through browser geolocation
- Complaint ticket IDs and status tracking
- Admin dashboard and status updates
- OpenStreetMap-based complaint map
- PostgreSQL/PostGIS Docker environment; SQLite fallback for local development

## Run with Docker (recommended)
1. Install Docker Desktop.
2. Copy `.env.example` to `.env`.
3. Optionally set `GEMINI_API_KEY` in `.env` (real Gemini vision integration is not implemented in this MVP yet).
4. Run:

```bash
docker compose up --build
```

5. Open http://localhost:8000

## Run locally without Docker
Requires Python 3.11+.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

Open http://127.0.0.1:8000. Local mode uses SQLite by default and creates `civicsathi.db` in the working directory.

## API docs
Open http://localhost:8000/docs

## Important demo limitations
- The AI analysis endpoint currently uses filename/description keyword matching as a clearly labelled demo fallback. It does not genuinely understand image contents. Connect Gemini Vision before claiming real image recognition.
- Department routing is a configurable prototype mapping, not a live municipal integration.
- Admin mode is a demo workflow and is not protected by authentication yet. Do not expose it publicly with real citizen data.
- Browser location requires user permission and a secure context (localhost or HTTPS).
- Do not upload sensitive personal information. Use sample images for demos.

## Main structure
- `frontend/` — plain HTML, CSS and JavaScript
- `backend/app/main.py` — FastAPI API and database models
- `docker-compose.yml` — app + PostgreSQL/PostGIS
- `.env.example` — environment variable template

## Hackathon demo flow
1. Open Report an issue.
2. Select a category, enter a description and upload a sample image.
3. Click Analyze with CivicSathi AI.
4. Capture or enter coordinates and submit.
5. Show the ticket in My complaints.
6. Open Admin dashboard and change its status.
7. Show the report pin on the map.
