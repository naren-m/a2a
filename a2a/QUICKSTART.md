# Agent Tracer Quick Start ⚡

**Get started in 3 minutes!**

## Installation

```bash
# Install Agent Tracer
pip install -e .

# Install dependencies
pip install psycopg2-binary pydantic python-dateutil
```

## Verify Setup

```bash
# Test your installation
python test_setup.py
```

## Run Demo

```bash
# Simple getting started demo
python getting_started_demo.py

# Full AI agent example (requires Ollama)
cd examples
python ollama_agent.py
```

## Basic Usage

```python
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend
import psycopg2

# Setup (database optional)
db_conn = psycopg2.connect(dbname="agent_tracer_db", user="postgres", password="postgres", host="localhost")
storage = TraceStorageBackend(db_conn, "/tmp/traces")
client = TraceClient(storage)

# Start trace
trace_id = client.start_trace(
    trigger_type="user_request",
    triggered_by="api",
    metadata={"user_id": "123"}
)

# Add spans and steps
with client.span("My Agent", "agent"):
    client.add_step(
        name="Process",
        step_type="processing",
        input_data={"input": "data"},
        output_data={"status": "completed"}
    )

    # Record decision
    client.add_decision(
        name="Action",
        reasoning="Because X",
        criteria=[{"factor": "confidence", "score": 0.9, "weight": 1.0}],
        final_score=0.9
    )

    # Store artifact
    client.add_artifact("Result", "output", "Success!")

# Complete
client.complete_trace(status="completed", summary={"result": "done"})
```

## Query Traces

```python
# By metadata
traces = storage.query_traces_by_metadata("user_id", "123")

# By trigger type
traces = storage.query_traces(
    trigger_type="user_request",
    limit=10,
    offset=0
)

# SQL
cursor.execute("SELECT * FROM agent_tracers WHERE status = 'completed' LIMIT 10")
```

## Trace Hierarchy

```
Trace
└── Span (agent/phase/action)
    ├── Step (operation)
    ├── Decision (reasoning + criteria)
    └── Artifact (output/data)
```

## Key Methods

| Method | Purpose |
|--------|---------|
| `start_trace()` | Begin new trace |
| `span()` | Create logical unit |
| `add_step()` | Record operation |
| `add_decision()` | Capture decision |
| `add_artifact()` | Store output |
| `complete_trace()` | Finalize trace |

## File Locations

- **Main README**: `README.md` - Project overview
- **Getting Started**: `GETTING_STARTED.md` - Detailed tutorial
- **Demo Script**: `getting_started_demo.py` - Simple example
- **Setup Test**: `test_setup.py` - Verify installation
- **Examples**: `examples/` - Real-world examples
- **Documentation**: `docs/` - Complete docs

## Database Setup

```bash
# Install PostgreSQL
brew install postgresql@14  # macOS
sudo apt install postgresql-14  # Ubuntu

# Start service
brew services start postgresql@14  # macOS
sudo systemctl start postgresql  # Ubuntu

# Create database
python examples/setup_database.py localhost agent_tracer_db postgres postgres
```

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Import error | `pip install -e .` |
| Database error | Start PostgreSQL or run without DB |
| Permission error | `chmod 755 /tmp/agent_tracers` |
| Missing module | `pip install psycopg2-binary pydantic python-dateutil` |

## Next Steps

1. ✅ Run `python test_setup.py`
2. ✅ Run `python getting_started_demo.py`
3. ✅ Read `GETTING_STARTED.md`
4. ✅ Try `examples/ollama_agent.py`
5. ✅ Build your own agent!

## Support

- 📖 [Full Documentation](docs/)
- 🚀 [Examples](examples/)
- 💬 [GitHub Issues](https://github.com/your-repo/issues)

---

**Ready?** Run `python getting_started_demo.py` now! 🎉
