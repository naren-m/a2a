.PHONY: help demo test clean install

# Python commands
PYTHON := python3
PIP := pip3

# Default target
help:
	@echo "A2A System - Makefile Commands"
	@echo "=============================="
	@echo ""
	@echo "Setup:"
	@echo "  make install    - Install A2A system and dependencies"
	@echo ""
	@echo "Demo:"
	@echo "  make demo       - Run main A2A system demo"
	@echo "  make demo-simple - Run simple 2-agent demo"
	@echo "  make demo-all   - Run all demos"
	@echo ""
	@echo "Testing:"
	@echo "  make test       - Run all tests"
	@echo "  make test-unit  - Run unit tests only"
	@echo "  make test-integration - Run integration tests"
	@echo ""
	@echo "Examples:"
	@echo "  make example-coordinator - Run coordinator example"
	@echo "  make example-custom      - Run custom agent example"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean      - Clean up traces and cache"
	@echo "  make clean-all  - Clean everything including venv"
	@echo ""

# Install dependencies
install:
	@echo "========================================"
	@echo "  Installing A2A System"
	@echo "========================================"
	@echo ""
	@echo "→ Installing dependencies..."
	@$(PIP) install -e .. -q
	@$(PIP) install -q pytest
	@echo "✓ A2A system installed"
	@echo ""
	@echo "Run 'make demo' to see it in action!"
	@echo ""

# Run main demo
demo:
	@echo "========================================"
	@echo "  Running A2A System Demo"
	@echo "========================================"
	@echo ""
	@$(PYTHON) a2a_system.py
	@echo ""

# Run simple demo
demo-simple:
	@echo "========================================"
	@echo "  Running Simple A2A Demo"
	@echo "========================================"
	@echo ""
	@$(PYTHON) examples/simple_a2a.py
	@echo ""

# Run all demos
demo-all: demo demo-simple
	@echo "✅ All demos complete!"

# Run all tests
test:
	@echo "========================================"
	@echo "  Running A2A Tests"
	@echo "========================================"
	@echo ""
	@$(PYTHON) -m pytest tests/ -v
	@echo ""

# Run unit tests
test-unit:
	@echo "Running unit tests..."
	@$(PYTHON) -m pytest tests/test_agents.py tests/test_messages.py -v

# Run integration tests
test-integration:
	@echo "Running integration tests..."
	@$(PYTHON) -m pytest tests/test_integration.py -v

# Run coordinator example
example-coordinator:
	@$(PYTHON) examples/coordinator_example.py

# Run custom agent example
example-custom:
	@$(PYTHON) examples/custom_agent_example.py

# Clean up traces and cache
clean:
	@echo "========================================"
	@echo "  Cleaning A2A System"
	@echo "========================================"
	@echo ""
	@echo "→ Removing trace files..."
	@find /tmp /var/folders -type d -name "a2a_traces_*" 2>/dev/null -exec rm -rf {} + 2>/dev/null || true
	@echo "→ Removing Python cache..."
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@echo "✓ Cleanup complete"
	@echo ""

# Clean everything
clean-all: clean
	@echo "→ Removing pytest cache..."
	@rm -rf .pytest_cache 2>/dev/null || true
	@echo "✓ All cleanup complete"
	@echo ""
