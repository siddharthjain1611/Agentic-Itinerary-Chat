.PHONY: help install dev test eval check clean

help:
	@echo "install  install Python dependencies"
	@echo "dev      run the API with reload on :8000"
	@echo "test     run the unit + integration suite"
	@echo "eval     run the golden eval suite (writes evals/latest.json)"
	@echo "check    test + eval, the CI gate"
	@echo "clean    remove traces and build artefacts"

install:
	python3 -m pip install -r requirements.txt

dev:
	python3 -m uvicorn server.api:app --reload --port 8000

test:
	python3 tests/test_pipeline.py

eval:
	python3 -m server.evals.run

check: test eval

clean:
	rm -rf traces/ evals/run-*.json
	find . -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true