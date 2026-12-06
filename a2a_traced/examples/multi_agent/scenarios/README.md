# Multi-Agent Scenarios

This directory contains realistic multi-agent workflow scenarios demonstrating automatic tracing with the `@traced_agent` decorator.

## Available Scenarios

### Software Development (software_dev.py)

**Demonstrates**: Authentication feature design workflow with 4 coordinated agents

**Agents**:
- **CoordinatorAgent**: Orchestrates the workflow (3 nodes: analyze_task, delegate, aggregate)
- **ResearchAgent**: Researches authentication methods (2 nodes: research, validate)
- **AnalysisAgent**: Security analysis (2 nodes: analyze_security, recommend)
- **SynthesisAgent**: Implementation planning (1 node: synthesize)

**Workflow**:
1. Coordinator analyzes task requirements
2. Research agent investigates auth methods
3. Analysis agent evaluates security implications
4. Synthesis agent creates implementation plan
5. Coordinator aggregates all results

**Key Features**:
- Zero tracing code in agent logic
- Automatic LLM call capture via LangChain callbacks
- Node execution tracking
- Decision extraction from LLM responses
- Export to Jaeger for visualization

**Usage**:
```bash
# Make sure Ollama is running with llama2 model
make check-ollama

# Run the scenario
cd /Users/nmudivar/Projects/work/agent_proj/a2a_traced
PYTHONPATH="/Users/nmudivar/Projects/work/agent_proj:/Users/nmudivar/Projects/work/agent_proj/a2a_traced" \
  .venv/bin/python3.13 examples/multi_agent/scenarios/software_dev.py
```

**Output**:
- Console output showing each step
- Trace stored in `traces/software_dev_scenario/`
- Trace sent to Jaeger at http://localhost:9411
- View in Jaeger UI at http://localhost:16686

## Architecture

### Tracing Integration

The `@traced_agent` decorator provides automatic tracing by:

1. **Callback Injection**: Injects `ComprehensiveTracingCallback` into agent's `callbacks` list
2. **Zero Code Changes**: No tracing code needed in agent logic
3. **LangGraph Integration**: Captures node execution, LLM calls, state transitions
4. **Decision Extraction**: Parses LLM responses into structured decisions

### Decorator Pattern

```python
from a2a_traced.decorators import traced_agent

# Apply decorator to agent class
TracedAgent = traced_agent(trace_client)(MyAgent)

# Create instance - callbacks automatically injected
agent = TracedAgent(
    agent_id="my_agent",
    role="My Role",
    model="llama2",
    temperature=0.7
)

# Run agent - tracing happens automatically
result = await agent.run({"task": "Do something"})
```

### Workflow Structure

Each agent:
- Inherits from `BaseLangGraphAgent`
- Implements `_build_graph()` to define LangGraph workflow
- Node methods use `await self.llm.ainvoke(prompt, config={"callbacks": self.callbacks})`
- Returns state updates (dicts with results, context, messages)

## Testing

### Unit Tests

Test agent instantiation and structure without Ollama:

```bash
# Test basic agent structure
PYTHONPATH="/Users/nmudivar/Projects/work/agent_proj:/Users/nmudivar/Projects/work/agent_proj/a2a_traced" \
  .venv/bin/python3.13 examples/multi_agent/scenarios/test_software_dev.py

# Test decorator integration
PYTHONPATH="/Users/nmudivar/Projects/work/agent_proj:/Users/nmudivar/Projects/work/agent_proj/a2a_traced" \
  .venv/bin/python3.13 examples/multi_agent/scenarios/test_decorator_integration.py
```

### Integration Tests

Full workflow execution with Ollama (requires Ollama running):

```bash
# Run full scenario with LLM calls
PYTHONPATH="/Users/nmudivar/Projects/work/agent_proj:/Users/nmudivar/Projects/work/agent_proj/a2a_traced" \
  .venv/bin/python3.13 examples/multi_agent/scenarios/software_dev.py
```

## Trace Output

Each scenario generates:

1. **Console Output**: Step-by-step progress with agent responses
2. **Trace Files**: JSON traces in `traces/<scenario_name>/`
3. **Jaeger Export**: Traces sent to Jaeger for visualization

### Viewing Traces

**Jaeger UI**: http://localhost:16686
- Service name: `software-dev-scenario`
- Search for traces by scenario name
- View spans, timing, and decision data

## Creating New Scenarios

To create a new scenario:

1. Create agent classes inheriting from `BaseLangGraphAgent`
2. Implement `_build_graph()` with LangGraph workflow
3. Define node methods using `self.llm.ainvoke()`
4. Create runner function that:
   - Creates trace_client with storage
   - Applies `@traced_agent` decorator to agents
   - Runs workflow coordinating agents
   - Completes trace and exports to Jaeger

Example template:

```python
from langgraph.graph import StateGraph, END
from a2a_traced.decorators import traced_agent
from examples.multi_agent.base_agent import BaseLangGraphAgent, MultiAgentState

class MyAgent(BaseLangGraphAgent):
    def _build_graph(self):
        workflow = StateGraph(MultiAgentState)
        workflow.add_node("my_node", self.my_node)
        workflow.set_entry_point("my_node")
        workflow.add_edge("my_node", END)
        return workflow.compile()

    async def my_node(self, state: MultiAgentState):
        result = await self.llm.ainvoke(
            "Your prompt here",
            config={"callbacks": self.callbacks}
        )
        return {"results": {"my_result": result.content}}

async def run_my_scenario():
    storage = TraceStorageBackend(db_conn=None, storage_dir="traces/my_scenario")
    trace_client = TraceClient(storage)
    trace_id = trace_client.start_trace(...)

    TracedMyAgent = traced_agent(trace_client)(MyAgent)
    agent = TracedMyAgent(...)
    result = await agent.run({"task": "..."})

    trace_client.complete_trace(status="completed", summary={...})
    # Export to Jaeger...
```

## Requirements

- Ollama running locally (for full scenarios)
- llama2 model installed: `ollama pull llama2`
- LangGraph and LangChain dependencies: `make install-multi-agent`
- Jaeger running (optional, for visualization): `docker-compose up jaeger`

## Troubleshooting

**Ollama not running**:
```bash
# Start Ollama
ollama serve

# Pull llama2 model
ollama pull llama2

# Verify setup
make check-ollama
```

**Jaeger not receiving traces**:
```bash
# Check Jaeger is running
docker ps | grep jaeger

# Start Jaeger if not running
docker-compose up -d jaeger

# Verify Zipkin endpoint accessible
curl http://localhost:9411/api/v2/services
```

**Import errors**:
```bash
# Ensure PYTHONPATH includes both directories
export PYTHONPATH="/Users/nmudivar/Projects/work/agent_proj:/Users/nmudivar/Projects/work/agent_proj/a2a_traced"

# Or use make targets which set PYTHONPATH automatically
make check-ollama
```
