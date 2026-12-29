.PHONY: install dev backend frontend test demo

install:
	python3 -m venv --system-site-packages .venv && ./.venv/bin/pip install -r backend/requirements.txt
	cd frontend && npm install

backend:
	cd backend && ../.venv/bin/uvicorn app.main:app --reload --port 8000

frontend:
	cd frontend && npm run dev

test:
	cd backend && ../.venv/bin/python -m pytest tests -q

demo:
	./.venv/bin/python backend/scripts/make_demo_data.py
