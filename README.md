# Waitlist

First cut: SQLite persistence, host login, guest join + validation, position polling, confirm/cancel, host queue (call / no-show), and in-app daily report.

Deferred (hooks already in the API/schema): live ETA, WhatsApp/email workers, WebSockets.

## Run with Docker

```bash
cp .env.example .env
docker compose up --build
```

- App: http://localhost:8080
- Guest form (QR target): http://localhost:8080/join/demo
- Host login: http://localhost:8080/login (`HOST_EMAIL` / `HOST_PASSWORD` from `.env`)
- API: http://localhost:8000/docs

```bash
docker compose exec api pytest
```

Change `SECRET_KEY` and `HOST_PASSWORD` before any real deployment. The compose file binds the API to localhost ports only on your machine; do not publish it on the public internet with the example credentials.

## Local dev (without Docker)

Backend:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Vite proxies `/api` to `http://localhost:8000`.

## Guest position updates

The guest ticket page polls every 20 seconds, or every 5 seconds when position is below 5 (including position 0). The host queue refreshes every 20 seconds. WebSockets are intentionally out of this cut.

Called guests who do not confirm within 10 minutes (`CALL_TIMEOUT_SECONDS`) are marked as no-show automatically.
