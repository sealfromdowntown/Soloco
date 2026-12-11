# Drawing Board

A drawing board where one founder manages AI agents (Builder, Business) as company
departments, sees every run, and turns any failed run into a regression test.

## Layout

```
api/            FastAPI backend (Python)
  app/config.py     settings from .env
  app/db.py         Run and Event tables (append-only event log)
  app/events.py     event schema v1 + append/list helpers  <- agree this with your partner first
  app/gateway.py    the only code that holds the key: pricing, caps, records every call; ReplayGateway
  app/builder/adapter.py  interface the product depends on (start, events, approve, stop, restore)
  app/builder/loop.py     own small agent loop (fallback if the Codex SDK spike fails)
  app/main.py       HTTP routes: POST /runs, GET /runs, GET /runs/{id}/events
  tests/            unit tests (fake model client, no network)
evals/          regression cases + the runner CI uses (mock replay, no API cost)
spikes/         week 1 questions to answer before committing to the Codex SDK
web/            Next.js UI (run list + event timeline; React Flow canvas comes in Phase 1)
infra/          reference Postgres schema (append-only trigger)
docker-compose.yml   Postgres + pgvector
```

## Run it

```bash
cp .env.example .env            # add OPENAI_API_KEY, check the model ids
cd api && python -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"
pytest -q                       # should pass with no key and no database
uvicorn app.main:app --reload --port 8000   # uses SQLite (dev.db) unless DATABASE_URL is set
# second terminal
cd web && npm install && npm run dev        # http://localhost:3000
# Postgres instead of SQLite: docker compose up -d db, then set DATABASE_URL in .env
```

## Who starts where

- **You (agent side):** week 1 spike in `spikes/codex_spike.py`, then `app/builder/*`, the sandbox, gateway and evals.
- **Friend (product side):** `web/`, sign-in, GitHub, run timeline, then replay views.
- **Together, first:** agree `app/events.py` (event schema v1).

## Known gaps (on purpose)

- `POST /runs` only records the run. Starting the Builder in the background is the first Phase 1 task.
- `run_command` runs on the local machine. Do not use untrusted tasks until it runs in E2B.
- Model ids and prices in `.env.example` and `gateway.py` are placeholders to verify.
- No auth, no per-workspace isolation yet.
