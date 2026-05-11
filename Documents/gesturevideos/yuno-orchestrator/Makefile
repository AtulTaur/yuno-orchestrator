.PHONY: setup dev backend frontend test seed clean

setup:
	bash scripts/setup.sh

dev:
	bash scripts/dev.sh

backend:
	. .venv/bin/activate && cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

frontend:
	cd frontend && npm run dev -- --host

test:
	. .venv/bin/activate && cd backend && pytest -q

seed:
	. .venv/bin/activate && cd backend && python -m app.seed

clean:
	rm -rf .venv frontend/node_modules backend/yuno.db backend/.pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
