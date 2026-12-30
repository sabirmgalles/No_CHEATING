# SENTINEL-RF AI - Detect. Analyze. Prevent.
Exam-integrity decision-support platform: vision + RF + explainable fusion + human review. Created by Sabir Mgalles.
Indicators only: never proof of cheating, no automatic sanctions, no interception or decoding of communications.

## Quick start (Docker)
    cp .env.example .env        # demo values
    docker compose up --build
    # UI + API on http://localhost:8000 (API docs: /docs)
    # logins: admin|teacher|supervisor|sensor @sentinel.rf (password = DEMO_PASSWORD)

## Local (SQLite, no Docker)
    pip install -r backend/requirements.txt
    export PYTHONPATH=. SIMULATION=1
    uvicorn backend.app.main:app --reload

## Frontend (React + TypeScript + Tailwind + React Three Fiber)
    cd frontend && npm install && npm run dev      # http://localhost:5173 (proxies /api and /ws to :8000)

## AI and sensors
    pip install -r requirements-ai.txt
    python -m data_science.simulate_sessions && python -m data_science.train   # realistic simulated data, session-split evaluation
    python -m data_science.import_reviews --user admin@sentinel.rf --password ... --merge   # retrain on supervisor-reviewed incidents
    python -m rf_monitoring.run --source simulated --exam 1
    python -m computer_vision.virtual_camera --exam 1 --camera-id 1 --password $DEMO_PASSWORD   # full CV chain, no hardware
    pip install -r requirements-cv.txt                                                           # gateway deps (pinned mediapipe)
    python -m computer_vision.check_camera --source 0 --grid 4x6                                 # diagnose webcam, FPS, zone overlay
    export SENTINEL_API_KEY=srf_...                                                              # scoped key: Administration > API keys
    python -m computer_vision.run --camera-id 1 --exam 1 --source 0                              # real webcam/RTSP; zones come from the seat map
    # full guide: documentation/WEBCAM.md

Tests: `python -m pytest tests -q` (51 unit/API/security tests + real-MediaPipe tests when requirements-cv is installed) and `python -m pytest e2e -q` (22 browser tests: dashboard, admin screens, security, CSP, see documentation/TESTING.md). GitHub Actions (`.github/workflows/ci.yml`) runs backend, frontend build, real-CV and e2e jobs on every push/PR.

## Production
    cp .env.prod.example .env.prod      # JWT_SECRET, ENCRYPTION_KEY, domain... (the app refuses to start if anything is weak)
    docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build        # HTTPS via Caddy, only 80/443 exposed
    docker compose -f docker-compose.prod.yml --env-file .env.prod run --rm backend python -m backend.app.cli create-admin --email you@univ.tn
    # sensors: Administration > API keys (or `... cli create-api-key --name cam-left --kind camera`)
Full checklist and honest limits: `documentation/SECURITY.md`. Get ethics/legal approval and inform students before any camera or RF use.
Status: backend, fusion, CV, RF, data science, React frontend (dashboard + admin screens), security hardening and tests work. `frontend/demo` is the older single-file prototype.
