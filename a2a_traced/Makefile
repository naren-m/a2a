# A2A Traced - Makefile
# Manages virtual environment and common tasks

VENV := .venv
PYTHON := $(VENV)/bin/python
PIP := $(VENV)/bin/pip
PYTEST := $(VENV)/bin/pytest
AGENT_TRACER_DIR := $(shell cd .. && pwd)
PROJECT_DIR := $(shell pwd)

.PHONY: help venv install demo test test-unit test-integration test-imports export-jaeger send-to-jaeger jaeger-ui check-ollama install-multi-agent demo-multi-agent demo-software-dev demo-data-pipeline demo-incident clean clean-all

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
	@echo "make export-jaeger - Export traces to Jaeger JSON format"
	@echo "make send-to-jaeger - Send traces to Jaeger UI (via Zipkin)"
	@echo "make jaeger-ui     - Start Jaeger UI (requires Docker)"
	@echo "make install-multi-agent - Install LangGraph and Ollama dependencies"
	@echo "make check-ollama  - Verify Ollama setup for multi-agent examples"
	@echo "make demo-multi-agent - Run all multi-agent scenarios with tracing"
	@echo "make demo-software-dev - Run software development scenario only"
	@echo "make demo-data-pipeline - Run data pipeline scenario only"
	@echo "make demo-incident - Run incident response scenario only"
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

# Export traces to Jaeger format
export-jaeger: venv
	@if [ ! -d "$(VENV)/lib" ]; then \
		echo "Virtual environment not set up. Run 'make install' first."; \
		exit 1; \
	fi
	@if [ ! -d "traces/" ]; then \
		echo "No traces directory found. Run 'make demo' first to generate traces."; \
		exit 1; \
	fi
	@echo "Exporting traces to Jaeger format..."
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTHON) examples/export_to_jaeger.py traces/ jaeger_traces/
	@echo ""
	@echo "✓ Jaeger traces available in ./jaeger_traces/"
	@echo ""
	@echo "To view in Jaeger:"
	@echo "  1. Run: make jaeger-ui"
	@echo "  2. Open: http://localhost:16686"
	@echo "  3. Service: a2a-agent"

# Send traces to Jaeger UI (via Zipkin endpoint)
send-to-jaeger: venv
	@if [ ! -d "$(VENV)/lib" ]; then \
		echo "Virtual environment not set up. Run 'make install' first."; \
		exit 1; \
	fi
	@if [ ! -d "traces/" ]; then \
		echo "No traces directory found. Run 'make demo' first to generate traces."; \
		exit 1; \
	fi
	@echo "Sending traces to Jaeger..."
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTHON) -c "from a2a_traced.exporters import ZipkinExporter; import json; from pathlib import Path; [ZipkinExporter(service_name='a2a-agent').send_to_jaeger(json.load(open(f))) for f in Path('traces').glob('*/trace.json')]"
	@echo ""
	@echo "✓ Traces sent to Jaeger UI"
	@echo ""
	@echo "View at: http://localhost:16686"
	@echo "Service: a2a-agent"

# Start Jaeger UI (requires Docker)
jaeger-ui:
	@echo "Starting Jaeger all-in-one (UI + collector)..."
	@echo "This requires Docker to be installed and running."
	@echo ""
	@docker run -d --name jaeger \
		-p 16686:16686 \
		-p 14268:14268 \
		jaegertracing/all-in-one:latest && \
		echo "✓ Jaeger started successfully" && \
		echo "" && \
		echo "Jaeger UI: http://localhost:16686" && \
		echo "Collector: http://localhost:14268/api/traces" && \
		echo "" && \
		echo "To stop: docker stop jaeger && docker rm jaeger" || \
		(docker start jaeger 2>/dev/null && \
		echo "✓ Jaeger already running" && \
		echo "" && \
		echo "Jaeger UI: http://localhost:16686") || \
		echo "✗ Failed to start Jaeger. Make sure Docker is installed and running."

# Install multi-agent dependencies
install-multi-agent: install
	@echo "Installing LangGraph and Ollama dependencies..."
	@$(PIP) install -r examples/multi_agent/requirements.txt
	@echo "✓ Multi-agent dependencies installed"
	@echo ""
	@echo "Next: Run 'make check-ollama' to verify Ollama is ready"

# Check Ollama setup
check-ollama: venv
	@echo "Checking Ollama setup..."
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTHON) examples/multi_agent/ollama_setup.py

# Run all multi-agent scenarios
demo-multi-agent: check-ollama
	@echo "Running all multi-agent scenarios with tracing..."
	@echo "=================================================="
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTHON) examples/multi_agent/run_all_scenarios.py
	@echo ""
	@echo "✓ All scenarios complete. View traces at http://localhost:16686"

# Run software development scenario
demo-software-dev: check-ollama
	@echo "Running Software Development Team scenario..."
	@echo "=============================================="
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTHON) -c "from examples.multi_agent.scenarios.run_software_dev import run_software_dev_scenario; run_software_dev_scenario()"
	@echo ""
	@echo "✓ Scenario complete. View traces at http://localhost:16686 (service: software-dev-team)"

# Run data pipeline scenario
demo-data-pipeline: check-ollama
	@echo "Running Data Pipeline Processing scenario..."
	@echo "=============================================="
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTHON) -c "from examples.multi_agent.scenarios.run_data_pipeline import run_data_pipeline_scenario; run_data_pipeline_scenario()"
	@echo ""
	@echo "✓ Scenario complete. View traces at http://localhost:16686 (service: data-pipeline)"

# Run incident response scenario
demo-incident: check-ollama
	@echo "Running Incident Response Team scenario..."
	@echo "=============================================="
	@PYTHONPATH="$(AGENT_TRACER_DIR):$(PROJECT_DIR)" $(PYTHON) -c "from examples.multi_agent.scenarios.run_incident_response import run_incident_response_scenario; run_incident_response_scenario()"
	@echo ""
	@echo "✓ Scenario complete. View traces at http://localhost:16686 (service: incident-response-team)"

# Clean traces and cache
clean:
	@echo "Cleaning traces and cache..."
	@rm -rf traces/
	@rm -rf jaeger_traces/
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
