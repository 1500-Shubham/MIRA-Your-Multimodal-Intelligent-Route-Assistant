.PHONY: install run notebook

install:
	python -m pip install -r backend/requirements.txt

run:
	cd backend && python main.py

notebook:
	cd backend && jupyter lab notebooks
