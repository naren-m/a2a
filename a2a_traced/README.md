# A2A Traced

**Comprehensive tracing and observability for A2A Protocol agents with full LLM decision tracking.**

A2A Traced wraps the a2a-python SDK with the agent_tracer library to provide real-time monitoring, debugging, and analysis of agent interactions. Features decorator-based instrumentation, automatic LLM context capture, and structured decision extraction.

---

## 🚀 Installation

```bash
# Install with all dependencies
pip install a2a_traced

# Or install in development mode
pip install -e .[dev,llm]
```

### Requirements
- Python 3.9+
- agent_tracer >= 2.1.0
- pydantic >= 2.0.0

---

## ⚡ Quick Start

```python
import asyncio
from pathlib import Path
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend
from a2a_traced.decorators import traced_agent, traced_llm_call
from a2a_traced.decision_models import AgentDecision, DecisionCriteria
from a2a_traced.context_capture import LLMContextCaptureMixin

# Initialize tracer with file-based storage
traces_dir = Path("./traces")
traces_dir.mkdir(exist_ok=True)
storage_backend = TraceStorageBackend(db_conn=None, storage_dir=str(traces_dir))
trace_client = TraceClient(storage_backend)

# Decorate your agent
@traced_agent(trace_client, fail_safe=True)
class MyAgent(LLMContextCaptureMixin):
    """Your agent with automatic tracing."""

    @traced_llm_call(trace_client)
    async def call_llm(self, prompt: str) -> AgentDecision:
        # Your LLM call here
        return AgentDecision(
            action="execute_plan",
            reasoning="Task requires sequential execution",
            confidence=0.85,
            alternatives_considered=["parallel", "delegate"],
            criteria=[
                DecisionCriteria(
                    factor="complexity",
                    score=0.9,
                    weight=0.5
                )
            ],
            context_used={"prompt": prompt}
        )

    async def run(self, task: dict):
        decision = await self.call_llm(f"Process: {task['description']}")
        return {"status": "completed", "action": decision.action}

# Run your agent (tracing happens automatically)
async def main():
    agent = MyAgent()
    result = await agent.run({"description": "Analyze data"})
    print(f"Result: {result}")
    print("Traces saved to: ./traces/")

asyncio.run(main())
```

---

## 📦 Features

### 🎯 Core Decorators

| Decorator | Purpose | Key Features |
|-----------|---------|--------------|
| `@traced_agent` | Trace entire agent execution | Auto span creation, context propagation, fail-safe mode |
| `@traced_llm_call` | Trace LLM calls with decisions | Context capture, decision extraction, alternatives logging |
| `@traced_function` | Trace async functions | Custom span names, nested tracing |
| `@traced_tool` | Trace tool executions | Input/output logging, step tracking |

### 🧠 Decision Models

**AgentDecision**: Structured decision output with reasoning
- `action`: The chosen action
- `reasoning`: Why this action was chosen
- `confidence`: Confidence score (0.0-1.0)
- `alternatives_considered`: Other options evaluated
- `criteria`: Evaluation criteria with scores and weights
- `context_used`: Information considered in the decision

**DecisionCriteria**: Evaluation factors
- `factor`: Evaluation factor name
- `score`: Score for this factor (0.0-1.0)
- `weight`: Weight of this factor (0.0-1.0)
- `reasoning`: Explanation for the score

**LLMContext**: Context provided to LLM
- `model`: LLM model name
- `temperature`: Temperature setting
- `messages`: Conversation messages
- `prompt_tokens`: Token count estimate
- `tools_available`: Available tools list
- `agent_state`: Agent state dictionary

### 🛡️ Fail-Safe Tracing

Tracing errors never break your agent:
```python
@traced_agent(trace_client, fail_safe=True)  # Default
class RobustAgent:
    # Agent continues working even if tracing fails
    pass
```

### 🔗 Context Propagation

Automatic trace ID propagation across nested calls:
```python
from a2a_traced.context_propagation import (
    get_current_trace_id,
    set_current_trace_id
)

# Trace context flows automatically through @traced_agent
# and is available in nested calls
```

### 📸 Context Capture

Capture LLM context before calls using `LLMContextCaptureMixin`:
```python
class MyAgent(LLMContextCaptureMixin):
    def _capture_context(self, args, kwargs) -> LLMContext:
        return LLMContext(
            model="gpt-4",
            temperature=0.7,
            messages=[...],
            prompt_tokens=1000,
            tools_available=["search", "calculate"],
            agent_state={"mode": "planning"}
        )
```

### 🤝 Multi-Agent Workflows

**Unified tracing for multi-agent systems** using the `traced_workflow` context manager:

```python
from a2a_traced.workflow import traced_workflow
from a2a_traced.decorators import traced_agent

# Setup trace client
storage = TraceStorageBackend(db_conn=None, storage_dir="traces/")
trace_client = TraceClient(storage)

# Decorate your agents
@traced_agent(trace_client)
class CoordinatorAgent:
    async def run(self, task):
        return {"status": "coordinated"}

@traced_agent(trace_client)
class ResearchAgent:
    async def run(self, task):
        return {"findings": "data"}

# Run multi-agent workflow with unified tracing
async def main():
    async with traced_workflow(
        trace_client,
        workflow_name="Feature Design Workflow",
        metadata={
            "agents": ["coordinator", "research", "analysis"],
            "task": "Design authentication system"
        }
    ) as trace_id:
        print(f"Workflow trace: {trace_id}")

        # All agents participate in the same trace
        coord_result = await coordinator.run({"task": "coordinate"})
        research_result = await research.run({"task": "research"})

        return {"coord": coord_result, "research": research_result}
```

**Benefits:**
- **Single Unified Trace**: All agents appear as spans in one trace
- **Automatic Lifecycle**: Handles trace start, completion, and cleanup
- **Error Handling**: Properly marks traces as failed on errors
- **Clean Code**: No manual trace management boilerplate

**Jaeger UI View:**
```
Trace: Feature Design Workflow
├── Span: CoordinatorAgent
│   ├── Node: assess_task
│   └── LLM: ChatOllama
├── Span: ResearchAgent
│   ├── Node: research
│   └── LLM: ChatOllama
└── Span: AnalysisAgent
    └── ...
```

See `examples/multi_agent/` for complete multi-agent scenarios with LangGraph integration.

---

## 🏗️ Architecture

```
a2a_traced/
├── decorators.py           # Core tracing decorators
│   ├── @traced_agent       → Full agent execution tracing
│   ├── @traced_llm_call    → LLM call with decision extraction
│   ├── @traced_function    → Async function tracing
│   └── @traced_tool        → Tool execution tracing
│
├── workflow.py             # Multi-agent workflow tracing
│   └── traced_workflow()   → Unified trace context manager
│
├── decision_models.py      # Pydantic models for decisions
│   ├── AgentDecision       → Structured decision output
│   ├── DecisionCriteria    → Evaluation criteria
│   └── LLMContext          → LLM context snapshot
│
├── context_capture.py      # LLM context capture mixin
│   └── LLMContextCaptureMixin → Pre-call context capture
│
├── context_propagation.py  # Trace ID propagation
│   ├── get_current_trace_id() → Retrieve active trace ID
│   ├── set_current_trace_id() → Set trace context
│   └── clear_trace_context() → Cleanup after workflow
│
└── fail_safe.py            # Fail-safe wrapper
    └── FailSafeTraceClient → Error-tolerant tracing
```

### Integration Flow

**Single Agent:**
1. **@traced_agent** wraps agent.run()
2. Creates trace and sets context (via `set_current_trace_id`)
3. **@traced_llm_call** captures context before LLM
4. LLM returns **AgentDecision**
5. Decision extracted and logged with criteria
6. Trace completed with status and summary

**Multi-Agent Workflow:**
1. **traced_workflow** context manager creates root trace
2. Sets trace context for all nested operations
3. Each **@traced_agent** creates a child span (not a new trace)
4. LangGraph nodes and LLM calls create nested spans
5. Workflow completion triggers trace cleanup
6. Single unified trace visible in Jaeger UI

---

## 📚 Examples

### Complete Working Example

See `examples/traced_agent_demo.py` for a full working example:

```bash
# From the a2a_traced directory
python examples/traced_agent_demo.py
```

This demo shows:
- Agent tracing with `@traced_agent`
- LLM context capture with `LLMContextCaptureMixin`
- Decision extraction with criteria and reasoning
- Alternatives logging
- Fail-safe mode operation

### Custom Tool Tracing

```python
@traced_tool(trace_client)
async def search_database(query: str) -> dict:
    """Search tool with automatic tracing."""
    results = await db.search(query)
    return {"results": results, "count": len(results)}
```

### Nested Function Tracing

```python
@traced_function(trace_client, span_name="Data Processing")
async def process_data(data: list) -> dict:
    """Process data with custom span name."""
    processed = [transform(item) for item in data]
    return {"processed": processed}
```

### Multi-Agent Scenarios

Three complete multi-agent scenarios with LangGraph integration:

```bash
# Software Development Workflow (4 agents)
python examples/multi_agent/scenarios/software_dev.py

# Data Pipeline Processing (3 agents)
python examples/multi_agent/scenarios/data_pipeline.py

# Incident Response Management (3 agents)
python examples/multi_agent/scenarios/incident_response.py
```

Each scenario demonstrates:
- Unified workflow tracing with `traced_workflow`
- Multiple agents with LangGraph state machines
- Automatic LLM call tracing via callbacks
- Zero tracing code in agent logic
- Single trace visible in Jaeger UI at `http://localhost:16686`

See `examples/multi_agent/` directory for full source code.

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=a2a_traced --cov-report=html

# Run specific test categories
pytest tests/unit/ -v           # Unit tests
pytest tests/integration/ -v    # Integration tests
```

### Test Coverage

- ✅ **43+ tests** covering all decorators and models
- ✅ **Unit tests**: Core functionality and edge cases
- ✅ **Integration tests**: Real agent workflow simulation
- ✅ **Import tests**: Package structure validation

---

## 📊 What Gets Traced

| Component | Data Captured |
|-----------|---------------|
| **Agent Execution** | Start/end time, status, task metadata |
| **LLM Calls** | Model, temperature, messages, token count |
| **Decisions** | Action, reasoning, confidence, criteria scores |
| **Alternatives** | Considered options with evaluation |
| **Context** | Agent state, available tools, prompt data |
| **Tools** | Input parameters, output results, execution time |
| **Errors** | Exception type, message, stack trace |

---

## 🔧 Configuration

### Trace Client Setup

```python
from pathlib import Path
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend

# Basic file-based storage (no database required)
traces_dir = Path("./traces")
traces_dir.mkdir(exist_ok=True)
storage_backend = TraceStorageBackend(db_conn=None, storage_dir=str(traces_dir))
trace_client = TraceClient(storage_backend)

# With PostgreSQL database
import psycopg2
db_conn = psycopg2.connect("postgresql://user:pass@localhost/db")
storage_backend = TraceStorageBackend(db_conn=db_conn, storage_dir=str(traces_dir))
trace_client = TraceClient(storage_backend)
```

### Environment Variables

```bash
# Set trace output directory
export AGENT_TRACE_DIR="./my_traces"

# Set project name
export AGENT_PROJECT="my_agent_project"
```

---

## 🤝 Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

---

## 📄 License

MIT License - see LICENSE file for details

---

## 🔗 Links

- **agent_tracer**: [Core tracing library](https://github.com/your-org/agent_tracer)
- **a2a-python**: [A2A Protocol SDK](https://github.com/your-org/a2a-python)
- **Documentation**: [Full docs](https://docs.your-org.com/a2a-traced)

---

## 💡 Tips

1. **Enable fail-safe mode** in production to prevent tracing errors from breaking agents
2. **Use LLMContextCaptureMixin** to capture context before LLM calls
3. **Return AgentDecision objects** from LLM calls for automatic decision extraction
4. **Check trace files** in `./traces/` directory after agent execution
5. **Use custom span names** with `@traced_function` for better trace organization

---

## 🐛 Troubleshooting

**Q: Traces not appearing?**
A: Check that `trace_client` is initialized before decorator application and that the `log_dir` exists.

**Q: Agent failing with tracing errors?**
A: Enable `fail_safe=True` (default) in `@traced_agent` and `@traced_llm_call` decorators.

**Q: Decision not being extracted?**
A: Ensure your LLM call returns an `AgentDecision` object with required fields.

**Q: Context not being captured?**
A: Add `LLMContextCaptureMixin` to your agent class and implement `_capture_context()`.

---

**Status**: ✅ Production Ready | **Version**: 1.0.0 | **Python**: 3.9+
