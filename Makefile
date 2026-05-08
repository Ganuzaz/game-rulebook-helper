.PHONY: help install db-start db-stop db-status db-shell db-reset app run stop logs clean

# Use virtual environment
VENV = . venv/bin/activate &&

# Default target
help:
	@echo "Board Game Rules Assistant"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Quick Start:"
	@echo "  make run          Start database + app (all-in-one)"
	@echo "  make stop         Stop everything"
	@echo ""
	@echo "Database:"
	@echo "  make db-start     Start PostgreSQL container"
	@echo "  make db-stop      Stop PostgreSQL container"
	@echo "  make db-status    Check database status"
	@echo "  make db-shell     Open psql shell"
	@echo "  make db-reset     Delete all data and reset"
	@echo ""
	@echo "App:"
	@echo "  make app          Start Streamlit app only"
	@echo "  make install      Install Python dependencies"
	@echo ""
	@echo "Other:"
	@echo "  make logs         View database logs"
	@echo "  make clean        Stop all and clean up"

# Install dependencies
install:
	$(VENV) pip install -e .

# Database commands
db-start:
	@./scripts/db.sh start

db-stop:
	@./scripts/db.sh stop

db-status:
	@./scripts/db.sh status

db-shell:
	@./scripts/db.sh shell

db-reset:
	@./scripts/db.sh reset
	@./scripts/db.sh start

db-logs:
	@./scripts/db.sh logs

# App commands
app:
	$(VENV) streamlit run app/streamlit_app.py

# All-in-one: start db + app
run: db-start
	@echo ""
	@echo "Starting Streamlit app..."
	@echo "Opening http://localhost:8501"
	@echo ""
	$(VENV) streamlit run app/streamlit_app.py

# Stop everything
stop: db-stop
	@echo "Stopped all services"

# View logs
logs:
	@./scripts/db.sh logs

# Clean up
clean: db-stop
	@echo "Cleaning up..."
	@rm -rf output/page_images/*
	@rm -rf __pycache__ .pytest_cache
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@echo "Done"
