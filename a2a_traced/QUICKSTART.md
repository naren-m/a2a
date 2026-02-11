# A2A Traced - Quick Start Guide

## Setup (First Time)

```bash
# 1. Install everything in a virtual environment
make install

# This will:
# - Create .venv directory
# - Install agent_tracer (local dependency)
# - Install a2a_traced with all extras (dev, llm)
```

## Running the Demo

```bash
# Run the traced agent demo
make demo
```

**Expected Output:**
```
A2A Traced Agent Demo
======================================================================
[DemoAgent] Processing task: ...
[DemoAgent] Decision: create_subtasks
[DemoAgent] Confidence: 0.87
...
Trace saved to: ./traces/
```

Check the `./traces/` directory to see the complete trace JSON files.

## Running Tests

```bash
# Run all tests (43 tests)
make test

# Run specific test suites
make test-unit          # 32 unit tests
make test-integration   # 3 integration tests
make test-imports       # 8 import tests
```

## Viewing Traces

After running the demo, you can inspect the trace files:

```bash
# List trace files
ls -la traces/

# View a trace (pretty print)
cat traces/*.json | python -m json.tool

# Or use jq for better formatting
cat traces/*.json | jq '.'
```

## Cleanup

```bash
# Clean traces and cache (keeps venv)
make clean

# Clean everything including venv
make clean-all
```

## Development Workflow

1. **First time setup:**
   ```bash
   make install
   ```

2. **Run demo to see it working:**
   ```bash
   make demo
   ```

3. **Make changes to code**

4. **Run tests:**
   ```bash
   make test
   ```

5. **Run demo again:**
   ```bash
   make demo
   ```

## Makefile Commands Summary

| Command | Description |
|---------|-------------|
| `make help` | Show all available commands |
| `make venv` | Create virtual environment only |
| `make install` | Install package and dependencies |
| `make demo` | Run traced agent demo |
| `make test` | Run all tests (43 tests) |
| `make test-unit` | Run unit tests (32 tests) |
| `make test-integration` | Run integration tests (3 tests) |
| `make test-imports` | Run import tests (8 tests) |
| `make clean` | Clean traces and cache |
| `make clean-all` | Clean everything including venv |

## Troubleshooting

**Issue: "Virtual environment not set up"**
```bash
# Solution: Install first
make install
```

**Issue: "agent_tracer not found"**
```bash
# Solution: Make sure agent_tracer exists in parent directory
ls ../agent_tracer

# Reinstall
make clean-all
make install
```

**Issue: Tests failing**
```bash
# Check if all dependencies are installed
.venv/bin/pip list

# Reinstall
make clean-all
make install
make test
```

## Next Steps

- Check out the `examples/traced_agent_demo.py` to see how to use the package
- Read the `README.md` for detailed API documentation
- Explore the `tests/` directory for usage examples
- View trace files in `./traces/` after running the demo
