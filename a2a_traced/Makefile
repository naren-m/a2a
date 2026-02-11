# A2A Traced - Makefile
# Manages virtual environment and common tasks

VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest
AGENT_TRACER_DIR := $(shell cd .. && pwd)
PROJECT_DIR := $(shell pwd)

.PHONY: help venv install demo test test-unit test-integration test-imports clean clean-all

help:
	@echo "A2A Traced - Available Commands"
	@echo "================================"
	@echo "make venv          - Create virtual environment"
	@echo "make install       - Install package and dependencies in venv"
	@echo "make demo          - Run traced agent demo"
	@echo "make test          - Run all tests"
	@echo "make test-unit     - Run only unit tests"
	@echo "make test-integration - Run only integration tests"
	@echo "make test-imports  - Run only import tests"
	@echo "make clean         - Clean traces and cache"
	@echo "make clean-all     - Clean everything including venv"

# Create virtual environment
venv:
	@echo "Creating virtual environment..."
	@python3 -m venv $(VENV)
	@echo "✓ Virtual environment created at $(VENV)"

# Install package and dependencies
install: venv
	@echo "Installing dependencies in virtual environment..."
	@$(PIP) install pydantic>=2.0.0 python-dateutil>=2.8.0 pytest>=7.0.0 rich>=13.7.0
	@$(PIP) install a2a-sdk@git+https://github.com/a2aproject/a2a-python.git@v0.3.22
	@$(PIP) install pytest-asyncio>=0.21.0 pytest-mock>=3.11.0
	@echo "✓ Installation complete"
	@echo ""
	@echo "Note: Using PYTHONPATH mode (no editable install)"
	@echo "Packages loaded dynamically from ../agent_tracer and ./a2a_traced"

# Run the demo
demo: venv
	@if [ ! -d "$(VENV)/lib" ]; then \
		echo "Virtual environment not set up. Run 'make install' first."; \
		exit 1; \
	fi
	@echo "Running A2A Traced Demo..."
	@echo "=========================="
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTHON) examples/traced_agent_demo.py
	@echo ""
	@echo "Check ./traces/ directory for trace files"

# Run all tests
test: venv
	@if [ ! -d "$(VENV)/lib" ]; then \
		echo "Virtual environment not set up. Run 'make install' first."; \
		exit 1; \
	fi
	@echo "Running all tests..."
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTEST) tests/ -v --tb=short

# Run unit tests only
test-unit: venv
	@if [ ! -d "$(VENV)/lib" ]; then \
		echo "Virtual environment not set up. Run 'make install' first."; \
		exit 1; \
	fi
	@echo "Running unit tests..."
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTEST) tests/unit/ -v

# Run integration tests only
test-integration: venv
	@if [ ! -d "$(VENV)/lib" ]; then \
		echo "Virtual environment not set up. Run 'make install' first."; \
		exit 1; \
	fi
	@echo "Running integration tests..."
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTEST) tests/integration/ -v

# Run import tests only
test-imports: venv
	@if [ ! -d "$(VENV)/lib" ]; then \
		echo "Virtual environment not set up. Run 'make install' first."; \
		exit 1; \
	fi
	@echo "Running import tests..."
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTEST) tests/test_imports.py -v

# Clean traces and cache
clean:
	@echo "Cleaning traces and cache..."
	@rm -rf traces/
	@rm -rf __pycache__/
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	@find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	@echo "✓ Cleaned"

# Clean everything including virtual environment
clean-all: clean
	@echo "Removing virtual environment..."
	@rm -rf $(VENV)
	@echo "✓ All cleaned"
