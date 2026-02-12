# Jaeger Integration Guide

Complete guide for visualizing agent traces with Jaeger.

## 🚀 Quick Start

### 1. Start Jaeger

```bash
# Using docker-compose (recommended)
docker-compose up -d

# Or using docker directly
docker run -d \
  --name a2a-jaeger \
  -p 16686:16686 \
  -p 14268:14268 \
  jaegertracing/all-in-one:latest
```

### 2. Run Demo

```bash
# Run the Jaeger demo
python examples/jaeger_demo.py
```

### 3. View Traces

Open Jaeger UI: http://localhost:16686

- Select service: `research-agent-demo`
- Click "Find Traces"
- Click on a trace to see detailed spans

## 📊 What You'll See

The demo creates a trace with nested spans showing:

```
research_agent (agent)
├── search_web (tool)
├── analyze_data (function)
│   ├── call_llm (llm)
│   └── calculate (tool)
└── call_llm (llm)
```

Each span shows:
- Duration and timing
- Tags (operation type, model, provider)
- Logs (events, errors)
- Parent-child relationships

## 🔧 Jaeger Ports

| Port  | Purpose                |
|-------|------------------------|
| 16686 | Jaeger UI              |
| 14268 | Collector HTTP         |
| 14250 | Collector gRPC         |
| 6831  | Agent Thrift compact   |
| 6832  | Agent Thrift binary    |
| 9411  | Zipkin compatible      |

## 📝 Usage Patterns

### Export Existing Traces

```bash
# Export all traces to Jaeger format
python examples/export_to_jaeger.py traces/ jaeger_traces/

# Export and send to Jaeger
python examples/export_to_jaeger.py traces/ --send

# Custom service name
python examples/export_to_jaeger.py traces/ --service my-agent --send
```

### Programmatic Export

```python
from a2a_traced.exporters import JaegerExporter

# Create exporter
exporter = JaegerExporter(service_name="my-service")

# Export directory
exporter.export_directory("traces/", "jaeger_traces/")

# Send to Jaeger
import json
with open("traces/trace_id/trace.json", "r") as f:
    trace_data = json.load(f)
exporter.send_to_jaeger(trace_data, "http://localhost:14268/api/traces")
```

## 🔍 Understanding Traces

### Span Types

The exporter adds tags to identify span types:

- **agent**: Top-level agent operations
- **function**: Regular Python functions
- **tool**: Tool invocations
- **llm**: LLM API calls

### LLM Spans

LLM spans include special tags:
- `llm.model`: Model name (e.g., "gpt-4")
- `llm.provider`: Provider (e.g., "openai")
- `llm.prompt`: Input prompt (truncated)
- `llm.response`: Generated response (truncated)
- `llm.temperature`: Sampling temperature
- `llm.tokens.prompt`: Prompt token count
- `llm.tokens.completion`: Completion token count

### Tool Spans

Tool spans include:
- `tool.name`: Tool identifier
- `tool.input`: Tool input parameters
- `tool.output`: Tool execution results

## 🎯 Best Practices

### 1. Service Names

Use descriptive service names:
```python
exporter = JaegerExporter(service_name="production-research-agent")
```

### 2. Trace Sampling

For production, consider sampling:
```python
# Only trace every 10th request
if random.random() < 0.1:
    @traced_agent(name="my_agent")
    def my_agent():
        ...
```

### 3. Sensitive Data

The exporter automatically truncates:
- Prompts > 500 characters
- Responses > 500 characters

For sensitive data, add custom filtering:
```python
# In your decorator
@traced_llm_call(model="gpt-4")
def call_llm(prompt: str) -> str:
    # Filter sensitive info before tracing
    safe_prompt = filter_sensitive_data(prompt)
    ...
```

## 🛠 Troubleshooting

### Jaeger Not Starting

```bash
# Check if port is in use
lsof -i :16686

# Stop and remove container
docker-compose down
docker-compose up -d
```

### Traces Not Appearing

1. Check Jaeger is running:
   ```bash
   curl http://localhost:16686
   ```

2. Verify trace export:
   ```bash
   ls -la jaeger_traces/
   cat jaeger_traces/*.jaeger.json
   ```

3. Check service name matches:
   - In export script
   - In Jaeger UI dropdown

### Connection Refused

If `send_to_jaeger` fails:
```bash
# Check collector endpoint
curl -X POST http://localhost:14268/api/traces

# Verify network
docker network ls
docker network inspect a2a_a2a-network
```

## 🔗 Resources

- [Jaeger Documentation](https://www.jaegertracing.io/docs/)
- [Jaeger Architecture](https://www.jaegertracing.io/docs/architecture/)
- [OpenTelemetry](https://opentelemetry.io/)

## 📦 Production Deployment

For production, consider:

1. **Storage Backend**: Use Elasticsearch or Cassandra
2. **Sampling**: Configure sampling rates
3. **Security**: Enable authentication and TLS
4. **Scaling**: Deploy collector and query separately

Example production setup:
```yaml
services:
  jaeger-collector:
    image: jaegertracing/jaeger-collector
    environment:
      - SPAN_STORAGE_TYPE=elasticsearch
      - ES_SERVER_URLS=http://elasticsearch:9200

  jaeger-query:
    image: jaegertracing/jaeger-query
    environment:
      - SPAN_STORAGE_TYPE=elasticsearch
      - ES_SERVER_URLS=http://elasticsearch:9200
```
