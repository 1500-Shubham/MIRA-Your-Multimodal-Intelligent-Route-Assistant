.PHONY: install run notebook ui ui-install ui-build

install:
	python -m pip install -r backend/requirements.txt

run:
	cd backend && python main.py

notebook:
	cd backend && jupyter lab notebooks

ui-install:
	cd frontend && npm install

ui:
	cd frontend && npm run dev

ui-build:
	cd frontend && npm run build
