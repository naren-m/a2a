.PHONY: setup install test demo clean help

# Python commands
PYTHON := python3
PIP := pip3

help:
	@echo "Agent Tracer - Makefile Commands"
	@echo "================================"
	@echo ""
	@echo "Setup:"
	@echo "  make setup    - Install agent_tracer package"
	@echo "  make install  - Same as setup"
	@echo ""
	@echo "Testing:"
	@echo "  make test     - Run tests"
	@echo ""
	@echo "Demo:"
	@echo "  make demo     - Run example demos"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean    - Remove temporary files"
	@echo ""

setup install:
	@echo "Installing agent_tracer..."
	@$(PIP) install -e agent_tracer/
	@echo "✅ Installation complete!"

test:
	@echo "Running tests..."
	@$(PYTHON) -m pytest tests/
	@echo "✅ Tests complete!"

demo:
	@echo "Running demos..."
	@cd examples && $(PYTHON) -m agent_tracer.examples
	@echo "✅ Demo complete!"

clean:
	@echo "Cleaning up..."
	@find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	@find . -type f -name "*.pyc" -delete 2>/dev/null || true
	@find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	@echo "✅ Cleanup complete!"
