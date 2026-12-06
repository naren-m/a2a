# Agent Tracer - Quickstart Guide

This guide shows you how to integrate Agent Tracer with your AI agent system in 5 minutes.

## Installation

```bash
# Install dependencies
pip install psycopg2-binary pydantic python-dateutil

# Clone or download the library
git clone <your-repo-url>
cd agent_proj

# Setup database
python scripts/setup_database.py localhost agent_tracer_db postgres password
```

## Basic Usage

### 1. Initialize the Client

```python
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend
import psycopg2

# Connect to database
db_conn = psycopg2.connect(
    host="localhost",
    database="agent_tracer_db",
    user="postgres",
    password="password"
)

# Initialize storage and client
storage = TraceStorageBackend(db_conn, "/path/to/artifact/storage")
client = TraceClient(storage)
```

### 2. Start a Trace

The `metadata` field accepts **any dictionary** - structure it however you want for your agent system:

```python
trace_id = client.start_trace(
    trigger_type="webhook",      # Can be anything: "alert", "commit", "schedule", etc.
    triggered_by="your-system",  # Email, system name, or identifier
    metadata={
        # 🎯 Put WHATEVER fields your system needs here!
        "job_id": "test-job-123",
        "build_number": 456,
        "custom_field": "custom_value",
        "nested_data": {
            "key": "value"
        }
    }
)

print(f"Started trace: {trace_id}")
```

### 3. Create Spans (Phases/Agents)

Use spans to organize your agent's work:

```python
# Example 1: Simple span
with client.span("Data Collection", "phase"):
    # Your agent's work here
    pass

# Example 2: Nested spans (hierarchical)
with client.span("Investigation Phase", "phase"):
    with client.span("Git Tracker Agent", "agent"):
        # Agent-specific work
        pass

    with client.span("Log Analyzer Agent", "agent"):
        # Another agent's work
        pass
```

### 4. Add Steps (Actions)

Record individual actions within a span:

```python
with client.span("Data Collection", "phase"):
    # Step 1: Call external API
    client.add_step(
        name="Query Jenkins API",
        step_type="tool_call",
        input_data={"job_id": "test-job"},
        output_data={"tests_found": 45, "failures": 3}
    )

    # Step 2: Process data
    client.add_step(
        name="Parse Test Results",
        step_type="processing",
        input_data={"raw_results": "..."},
        output_data={"processed_count": 45}
    )
```

### 5. Capture Decisions

Record agent reasoning and decision-making:

```python
with client.span("Analysis Phase", "phase"):
    with client.span("Root Cause Agent", "agent"):
        client.add_decision(
            name="Identify Root Cause",
            reasoning="Commit abc123 modified auth module 2 hours before test failure. Temporal correlation score: 0.95",
            criteria=[
                {"factor": "temporal_proximity", "score": 0.95, "weight": 0.4},
                {"factor": "code_ownership", "score": 0.80, "weight": 0.3},
                {"factor": "test_coverage", "score": 0.70, "weight": 0.3}
            ],
            final_score=0.84
        )
```

### 6. Store Artifacts

Save evidence and data:

```python
with client.span("Evidence Collection", "phase"):
    # Store file content
    client.add_artifact(
        name="Authentication Service Logs",
        artifact_type="evidence",
        content={"log_lines": [...], "error_count": 5}
    )

    # Store analysis results
    client.add_artifact(
        name="Performance Metrics",
        artifact_type="metric",
        content={"cpu_usage": [85, 90, 95], "timestamps": [...]}
    )
```

### 7. Complete the Trace

```python
# Mark trace as completed
client.complete_trace(
    status="completed",  # or "failed", "cancelled"
    summary={
        "custom_metrics": {
            "confidence_score": 0.82,
            "root_cause": "NullPointerException in auth module",
            "recommendation": "Revert commit abc123"
        }
    }
)
```

## Complete Example

Here's a full working example:

```python
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend
import psycopg2

# Setup
db_conn = psycopg2.connect(host="localhost", database="agent_tracer_db",
                           user="postgres", password="password")
storage = TraceStorageBackend(db_conn, "/tmp/artifacts")
client = TraceClient(storage)

try:
    # Start trace
    trace_id = client.start_trace(
        trigger_type="webhook",
        triggered_by="jenkins",
        metadata={
            "job_id": "auth-service-tests",
            "build_number": 1234,
            "test_suite": "integration"
        }
    )

    # Data collection phase
    with client.span("Data Collection", "phase"):
        client.add_step(
            "Query Jenkins API",
            "tool_call",
            {"job_id": "auth-service-tests"},
            {"tests_found": 45, "failures": 3}
        )

    # Analysis phase
    with client.span("Analysis", "phase"):
        with client.span("Root Cause Agent", "agent"):
            client.add_decision(
                name="Identify Suspicious Commit",
                reasoning="Commit abc123 modified auth 2h before failure",
                criteria=[{"factor": "temporal_proximity", "score": 0.95}],
                final_score=0.84
            )

            client.add_artifact(
                name="Failed Test Details",
                artifact_type="evidence",
                content={"test_names": [...], "stack_traces": [...]}
            )

    # Complete
    client.complete_trace(
        status="completed",
        summary={
            "custom_metrics": {
                "confidence_score": 0.84,
                "root_cause": "NullPointerException in AuthService"
            }
        }
    )

    print(f"Trace completed: {trace_id}")

except Exception as e:
    print(f"Error: {e}")
    client.complete_trace(status="failed", summary={"error": str(e)})
```

## Querying Traces

After creating traces, you can query them:

```python
from agent_tracer.storage import TraceStorageBackend

storage = TraceStorageBackend(db_conn, "/tmp/artifacts")

# Query by metadata field (works with ANY field you put in metadata!)
traces = storage.query_traces_by_metadata("job_id", "auth-service-tests")

# Get specific trace
trace_data = storage.load_trace("trace_abc123")

# Get all spans for a trace
spans = storage.load_spans("trace_abc123")
```

## Next Steps

- See [USE_CASES.md](USE_CASES.md) for examples with different agent systems
- See [API.md](API.md) for complete API reference
- Customize metadata structure for your specific agent system
- Add your own artifact types and step types
- Integrate with your existing monitoring/logging infrastructure

## Tips

1. **Metadata is Generic** - Put ANY fields you need in the metadata dict
2. **Nested Spans** - Use hierarchical spans to organize complex workflows
3. **Decision Capture** - Record WHY agents made decisions, not just WHAT they did
4. **Artifacts** - Store evidence and data that supports your agent's conclusions
5. **Query by Metadata** - Use metadata fields to filter and find relevant traces
