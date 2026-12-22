.PHONY: install test run clean all

install:
	pip install -r requirements.txt

test:
	pytest -q

run:
	python -m src.pipeline

all: install test run

clean:
	rm -rf data/*.db data/processed reports/figures/*.png .pytest_cache
	find . -name __pycache__ -type d -exec rm -rf {} +
