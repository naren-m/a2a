# Jaeger Export Guide

## Overview

Export a2a-traced traces to Jaeger format for visualization in Jaeger UI or other distributed tracing systems.

## What Was Fixed

### 1. ✅ root_span_id Bug Fix (agent_tracer)

**Problem**: Trace-level `root_span_id` was always `null`

**Solution**: Modified `agent_tracer/core/trace_client.py` to set `root_span_id` to the top-level span (span with `parent_span_id == null`) when completing traces.

**Before**:
```json
{
  "trace_id": "trace_abc",
  "root_span_id": null,  ❌
  "spans": [...]
}
```

**After**:
```json
{
  "trace_id": "trace_abc",
  "root_span_id": "span_xyz",  ✅
  "spans": [...]
}
```

### 2. ✅ Jaeger Export Capability (a2a_traced)

**New Components**:
- `a2a_traced/exporters/jaeger.py` - JaegerExporter class
- `examples/export_to_jaeger.py` - CLI tool for export
- Makefile targets: `export-jaeger`, `jaeger-ui`

## Quick Start

### Method 1: Using Makefile (Easiest)

```bash
# 1. Generate some traces
make demo

# 2. Export to Jaeger format
make export-jaeger

# 3. Start Jaeger UI (requires Docker)
make jaeger-ui

# 4. Open browser to http://localhost:16686
# Service name: a2a-agent
```

### Method 2: Using Python Script

```bash
# Export single trace file
python examples/export_to_jaeger.py \
  traces/trace_abc/trace.json \
  output.jaeger.json

# Export all traces in directory
python examples/export_to_jaeger.py \
  traces/ \
  jaeger_traces/

# Custom service name
python examples/export_to_jaeger.py \
  traces/ \
  jaeger_traces/ \
  --service my-custom-agent
```

### Method 3: Using Python API

```python
from a2a_traced.exporters import JaegerExporter
import json

# Initialize exporter
exporter = JaegerExporter(service_name="my-agent")

# Load trace data
with open("traces/trace_abc/trace.json", 'r') as f:
    trace_data = json.load(f)

# Convert to Jaeger format
jaeger_data = exporter.convert_trace(trace_data)

# Save to file
with open("output.jaeger.json", 'w') as f:
    json.dump(jaeger_data, f, indent=2)

# Or send directly to Jaeger collector
exporter.send_to_jaeger(
    trace_data,
    collector_url="http://localhost:14268/api/traces"
)
```

## Jaeger Format Details

### What Gets Converted

**Trace Metadata** → Jaeger Process Tags:
- `trace_type` → tag
- Agent metadata → tags

**Spans** → Jaeger Spans:
- `span_id` → hashed to 16-char hex
- `parent_span_id` → CHILD_OF reference
- `name` → operationName
- `type` → span.kind tag
- `status` → status tag
- `start_time` → microseconds since epoch
- `duration_ms` → microseconds

**Steps** → Jaeger Logs:
- Each step becomes a log entry
- Contains: event, step_type, status, output

**Artifacts** → Jaeger Logs:
- Each artifact becomes a log entry
- Contains: event, artifact_type, content_type

**Errors** → Jaeger Tags:
- `error: true` tag
- `error.message` tag
- `error.type` tag

### Example Conversion

**agent_tracer format**:
```json
{
  "trace_id": "trace_abc-123",
  "root_span_id": "span_xyz",
  "spans": [{
    "span_id": "span_xyz",
    "parent_span_id": null,
    "name": "Agent Execution",
    "type": "agent",
    "start_time": "2026-02-11T20:00:00.000000+00:00",
    "duration_ms": 1500,
    "steps": [{
      "name": "LLM Decision",
      "step_type": "decision",
      "output": {"action": "create_subtasks"}
    }]
  }]
}
```

**Jaeger format**:
```json
{
  "data": [{
    "traceID": "8d7f3e2c1a4b9f5e",
    "spans": [{
      "traceID": "8d7f3e2c1a4b9f5e",
      "spanID": "9c8e7a6b5d4f",
      "operationName": "Agent Execution",
      "startTime": 1770845700000000,
      "duration": 1500000,
      "tags": [
        {"key": "span.kind", "type": "string", "value": "agent"}
      ],
      "logs": [{
        "timestamp": 1770845700000000,
        "fields": [
          {"key": "event", "type": "string", "value": "step: LLM Decision"},
          {"key": "step_type", "type": "string", "value": "decision"}
        ]
      }]
    }],
    "processes": {
      "p1": {"serviceName": "a2a-agent"}
    }
  }]
}
```

## Viewing in Jaeger

### Start Jaeger

**Option 1: Using Docker (Recommended)**
```bash
# Start Jaeger all-in-one
docker run -d --name jaeger \
  -p 16686:16686 \
  -p 14268:14268 \
  jaegertracing/all-in-one:latest

# Open UI: http://localhost:16686
```

**Option 2: Using Makefile**
```bash
make jaeger-ui
```

### Import Traces

1. **Manual Import** (if using file export):
   - Open Jaeger UI: http://localhost:16686
   - Currently, Jaeger UI doesn't support direct JSON import
   - You'll need to send traces via HTTP API (see below)

2. **HTTP API Import** (recommended):
```bash
# Export and send to Jaeger
python examples/export_to_jaeger.py traces/ --send

# Or with custom Jaeger URL
python examples/export_to_jaeger.py traces/ \
  --send \
  --jaeger-url http://localhost:14268/api/traces
```

### Search for Traces

1. Open Jaeger UI: http://localhost:16686
2. Select Service: `a2a-agent` (or your custom service name)
3. Click "Find Traces"
4. View span hierarchy, timings, tags, and logs

## Troubleshooting

### Issue: "Could not connect to Jaeger"

**Solution**: Make sure Jaeger is running
```bash
# Check if Jaeger is running
docker ps | grep jaeger

# If not, start it
make jaeger-ui

# Or manually
docker run -d -p 16686:16686 -p 14268:14268 jaegertracing/all-in-one:latest
```

### Issue: "No traces found in Jaeger UI"

**Solutions**:
1. Make sure you sent traces (not just exported to file)
2. Check the correct service name
3. Adjust time range in Jaeger UI
4. Check Jaeger logs:
   ```bash
   docker logs jaeger
   ```

### Issue: "Export script fails with import error"

**Solution**: Make sure PYTHONPATH is set correctly
```bash
# In a2a_traced directory
PYTHONPATH="/path/to/agent_proj:/path/to/agent_proj/a2a_traced" \
  python examples/export_to_jaeger.py traces/ jaeger_traces/

# Or use Makefile (handles PYTHONPATH automatically)
make export-jaeger
```

## Advanced Usage

### Custom Service Name

```python
exporter = JaegerExporter(service_name="my-custom-service")
```

Or via CLI:
```bash
python examples/export_to_jaeger.py traces/ output/ --service my-service
```

### Batch Processing

Export multiple trace directories:
```bash
for dir in trace_dir_*/; do
  python examples/export_to_jaeger.py "$dir" "jaeger_$dir" --send
done
```

### Integration with CI/CD

```bash
# In your CI/CD pipeline
make demo                    # Run tests/demo
make export-jaeger           # Export traces
make jaeger-ui               # Start Jaeger (if not running)

# Send to remote Jaeger instance
python examples/export_to_jaeger.py traces/ \
  --send \
  --jaeger-url http://jaeger.example.com:14268/api/traces
```

## Jaeger UI Features

Once traces are in Jaeger, you can:

### 1. **Trace Timeline**
- View complete trace timeline with all spans
- See parent-child relationships
- Identify slow spans and bottlenecks

### 2. **Span Details**
- View all span tags (status, type, metadata)
- See logs (steps, artifacts) with timestamps
- Inspect error details

### 3. **Search & Filter**
- Filter by operation name
- Filter by tags (e.g., status=failed)
- Filter by duration range
- Filter by time range

### 4. **Compare Traces**
- Compare multiple executions
- Identify performance regressions
- Analyze different agent behaviors

### 5. **Dependencies**
- Visualize service dependencies
- Understand call patterns
- Identify integration points

## File Structure

```
a2a_traced/
├── a2a_traced/
│   ├── exporters/
│   │   ├── __init__.py
│   │   └── jaeger.py          # JaegerExporter class
│   └── __init__.py             # Exports JaegerExporter
├── examples/
│   └── export_to_jaeger.py    # CLI export tool
├── traces/                     # Original traces
│   └── trace_abc/
│       └── trace.json
└── jaeger_traces/              # Exported Jaeger JSON
    └── trace_abc.jaeger.json
```

## Makefile Commands

```bash
make export-jaeger   # Export all traces to Jaeger format
make jaeger-ui       # Start Jaeger UI (requires Docker)
make clean           # Clean traces and jaeger_traces
```

## Next Steps

1. **Export traces**: `make export-jaeger`
2. **Start Jaeger**: `make jaeger-ui`
3. **View in UI**: http://localhost:16686
4. **Explore features**: Search, filter, compare traces
5. **Integrate**: Add to your CI/CD or monitoring workflow

## Related Files

- `agent_tracer/core/trace_client.py` - root_span_id fix
- `a2a_traced/exporters/jaeger.py` - Exporter implementation
- `examples/export_to_jaeger.py` - CLI tool
- `Makefile` - Export and UI targets
- `IMPLEMENTATION_COMPLETE.md` - Full implementation summary
