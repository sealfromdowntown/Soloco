.PHONY: db api web test lint
db:
	docker compose up -d db
api:
	cd api && uvicorn app.main:app --reload --port 8000
web:
	cd web && npm run dev
test:
	cd api && pytest -q
lint:
	cd api && ruff check . && ruff format --check .
