.PHONY: install run notebook

install:
	python -m pip install -r backend/requirements.txt

run:
	cd backend && uvicorn main:app --reload --port 8000

notebook:
	cd backend && jupyter lab notebooks
