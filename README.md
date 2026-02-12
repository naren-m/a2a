# Agent Tracer - Generic Tracing Library

**Universal tracing library for ANY AI agent system** - RCA, monitoring, CI/CD, orchestration, or custom agents.

## Features

✅ **100% Generic** - Zero domain-specific coupling
✅ **Flexible Metadata** - Any key-value pairs, stored as JSONB
✅ **Hierarchical Tracing** - Trace → Spans → Steps → Artifacts
✅ **Decision Capture** - Reasoning, criteria, confidence scores
✅ **Multi-Use Cases** - Works with RCA, monitoring, CI/CD, and more

## Quick Start

### Run the Demo (3 minutes)

```bash
# 1. Verify setup
python test_setup.py

# 2. Run simple demo
python getting_started_demo.py

# 3. See full example
cd examples && python ollama_agent.py
```

### Code Example

```python
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend
import psycopg2

# Setup
db_conn = psycopg2.connect(...)
storage = TraceStorageBackend(db_conn, "/path/to/storage")
client = TraceClient(storage)

# Start trace (with YOUR metadata structure)
trace_id = client.start_trace(
    trigger_type="webhook",  # or "alert", "commit", "schedule", etc.
    triggered_by="your-system",
    metadata={
        # ✅ Any fields you want!
        "your_field_1": "value1",
        "your_field_2": 123,
        "nested": {"data": "works too"}
    }
)

# Create spans and capture decisions
with client.span("My Agent", "agent"):
    client.add_decision(
        name="Make Decision",
        reasoning="Your reasoning here",
        criteria=[{"factor": "score", "score": 0.9, "weight": 1.0}],
        final_score=0.9
    )

# Complete
client.complete_trace(status="completed", summary={})
```

## Use Cases

### 1. RCA System
```python
client.start_trace("webhook", "jenkins", {
    "job_id": "auth-service-tests",
    "build_number": 456,
    "test_suite": "integration"
})
```

### 2. Monitoring System
```python
client.start_trace("alert", "prometheus", {
    "alert_name": "HighCPUUsage",
    "severity": "critical",
    "instance": "prod-server-03"
})
```

### 3. CI/CD System
```python
client.start_trace("commit", "github", {
    "repo": "myorg/myrepo",
    "commit_sha": "abc123",
    "branch": "main"
})
```

### 4. Custom Agent System
```python
client.start_trace("user_request", "api", {
    "request_id": "req_xyz",
    "endpoint": "/api/process",
    "user_id": "user123"
})
```

## Package Structure

This project contains two modular Python packages:

- **agent_tracer** - Core tracing library (independent)
- **a2a** - Agent-to-Agent communication system (depends on agent_tracer)

Both packages can be installed and used independently.

## Installation

### Quick Install (Development Mode)

```bash
# Install agent_tracer
pip install -e ./agent_tracer

# Install a2a (optional, for multi-agent systems)
pip install -e ./a2a

# Verify installation
python test_package_imports.py
```

### Production Install

```bash
# From PyPI (when published)
pip install agent-tracer
pip install a2a  # optional

# Or with dependencies
pip install psycopg2-binary pydantic python-dateutil

# Setup database
python scripts/setup_database.py localhost agent_tracer_db postgres password
```

**For detailed installation instructions, see [INSTALL.md](INSTALL.md)**

## Documentation

### Getting Started
- **[Quick Start](QUICKSTART.md)** - 3-minute setup guide ⚡
- **[Getting Started Guide](GETTING_STARTED.md)** - Complete tutorial with examples
- **[Setup Test](test_setup.py)** - Verify your installation
- **[Demo Script](getting_started_demo.py)** - Simple working example

### Agent-to-Agent (A2A) System 🤖
- **[A2A Documentation](a2a/README.md)** - Multi-agent communication system
- **[A2A Quick Start](a2a/QUICKSTART.md)** - Get started with A2A
- **Run**: `make demo-a2a` - See 4 agents communicating in real-time

### Reference
- [Detailed Quickstart](docs/QUICKSTART.md) - In-depth guide
- [Use Cases](docs/USE_CASES.md) - Real-world examples
- [API Reference](docs/API.md) - Complete API documentation
- [Examples](examples/README.md) - Full working examples

## License

MIT
