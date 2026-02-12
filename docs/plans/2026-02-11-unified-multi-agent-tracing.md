# Unified Multi-Agent Workflow Tracing Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Transform multi-agent tracing from separate per-agent traces to unified workflow traces with agent spans, enabling proper distributed tracing visualization in Jaeger.

**Architecture:** Implement trace context propagation using Python contextvars, create a workflow context manager for clean scenario integration, and modify the @traced_agent decorator to respect existing trace context.

**Tech Stack:** Python 3.11+, contextvars, agent_tracer, LangChain callbacks, async context managers

---

## Task 1: Enhance Context Propagation Module

**Files:**
- Modify: `a2a_traced/a2a_traced/context_propagation.py`

**Step 1: Add span stack tracking**

Extend the existing context propagation to track active spans for parent-child relationships:

```python
from contextvars import ContextVar
from typing import Optional, List, Any

# Existing trace ID context
_current_trace_id: ContextVar[Optional[str]] = ContextVar('trace_id', default=None)

# New: Span stack for nested span tracking
_current_span_stack: ContextVar[Optional[List[Any]]] = ContextVar('span_stack', default=None)

def get_current_trace_id() -> Optional[str]:
    """Get the current trace ID from context."""
    return _current_trace_id.get()

def set_current_trace_id(trace_id: Optional[str]) -> None:
    """Set the current trace ID in context."""
    _current_trace_id.set(trace_id)

def clear_trace_context() -> None:
    """Clear all trace context."""
    _current_trace_id.set(None)
    _current_span_stack.set(None)

def push_span(span_ctx: Any) -> None:
    """Push a span context onto the stack."""
    stack = _current_span_stack.get()
    if stack is None:
        stack = []
    stack.append(span_ctx)
    _current_span_stack.set(stack)

def pop_span() -> Optional[Any]:
    """Pop a span context from the stack."""
    stack = _current_span_stack.get()
    if stack and len(stack) > 0:
        span = stack.pop()
        _current_span_stack.set(stack)
        return span
    return None

def get_current_span() -> Optional[Any]:
    """Get the current active span without popping."""
    stack = _current_span_stack.get()
    if stack and len(stack) > 0:
        return stack[-1]
    return None
```

**Step 2: Run existing tests**

Run: `cd a2a_traced && python -m pytest tests/ -v -k context`
Expected: All context propagation tests pass

**Step 3: Commit**

```bash
git add a2a_traced/a2a_traced/context_propagation.py
git commit -m "feat: add span stack tracking to context propagation

- Add _current_span_stack ContextVar for nested spans
- Implement push_span, pop_span, get_current_span helpers
- Add clear_trace_context for cleanup"
```

---

## Task 2: Create Workflow Context Manager

**Files:**
- Create: `a2a_traced/a2a_traced/workflow.py`

**Step 1: Implement traced_workflow context manager**

Create the workflow tracing context manager:

```python
"""Workflow-level tracing utilities for multi-agent systems."""

from contextlib import asynccontextmanager
from typing import Optional, Dict, Any
import logging

from agent_tracer import TraceClient
from a2a_traced.context_propagation import (
    set_current_trace_id,
    clear_trace_context,
    get_current_trace_id
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def traced_workflow(
    trace_client: TraceClient,
    workflow_name: str,
    metadata: Optional[Dict[str, Any]] = None,
    trigger_type: str = "multi_agent_workflow"
):
    """Context manager for unified multi-agent workflow tracing.

    Starts a single trace that all agents within the context will participate in.
    Automatically handles trace lifecycle (start, context propagation, completion).

    Args:
        trace_client: TraceClient instance for recording traces
        workflow_name: Human-readable workflow name
        metadata: Optional metadata dict for the workflow trace
        trigger_type: Trace trigger type (default: "multi_agent_workflow")

    Usage:
        async with traced_workflow(
            trace_client,
            workflow_name="Incident Response",
            metadata={"task": "Database timeout", "severity": "high"}
        ) as trace_id:
            # All agent.run() calls automatically participate in this trace
            coordinator = traced_agent(trace_client)(CoordinatorAgent)(...)
            result1 = await coordinator.run(task)

            diagnostics = traced_agent(trace_client)(DiagnosticsAgent)(...)
            result2 = await diagnostics.run(task)

    Returns:
        trace_id: The workflow trace ID
    """
    # Check if we're already in a workflow context
    existing_trace = get_current_trace_id()
    if existing_trace:
        logger.warning(
            f"Already in trace context {existing_trace}, "
            f"nested workflow '{workflow_name}' will participate in existing trace"
        )
        yield existing_trace
        return

    # Start new workflow trace
    trace_id = trace_client.start_trace(
        trigger_type=trigger_type,
        triggered_by=workflow_name,
        metadata={
            "workflow_name": workflow_name,
            **(metadata or {})
        }
    )

    # Set context so all agents participate
    set_current_trace_id(trace_id)

    logger.info(f"Started workflow trace: {trace_id} ({workflow_name})")

    try:
        yield trace_id
    except Exception as e:
        # Mark trace as failed
        trace_client.complete_trace(
            status="failed",
            summary={
                "workflow_name": workflow_name,
                "error": str(e),
                "error_type": type(e).__name__
            }
        )
        logger.error(f"Workflow trace {trace_id} failed: {e}")
        raise
    else:
        # Mark trace as completed successfully
        trace_client.complete_trace(
            status="completed",
            summary={
                "workflow_name": workflow_name,
                "status": "success"
            }
        )
        logger.info(f"Workflow trace {trace_id} completed successfully")
    finally:
        # Clean up context
        clear_trace_context()
```

**Step 2: Add __init__.py export**

Update: `a2a_traced/a2a_traced/__init__.py`

Add export:
```python
from a2a_traced.workflow import traced_workflow

__all__ = ['traced_agent', 'traced_workflow', ...]
```

**Step 3: Commit**

```bash
git add a2a_traced/a2a_traced/workflow.py a2a_traced/a2a_traced/__init__.py
git commit -m "feat: add traced_workflow context manager

- Create workflow.py with traced_workflow async context manager
- Handles trace lifecycle (start, propagate, complete)
- Supports nested workflow detection
- Add export to __init__.py"
```

---

## Task 3: Modify traced_agent Decorator to Respect Context

**Files:**
- Modify: `a2a_traced/a2a_traced/decorators.py`

**Step 1: Update traced_run to check for existing trace**

Modify the `traced_run` function to participate in existing traces:

```python
@functools.wraps(original_run)
async def traced_run(self, task, **kwargs):
    # Wrap in fail-safe if requested
    tracer = FailSafeTraceClient(trace_client) if fail_safe else trace_client

    # Check if we're in a workflow context
    existing_trace = get_current_trace_id()

    if existing_trace:
        # Participate in existing trace - create span only
        agent_name = agent_class.__name__

        with tracer.span(f"{agent_name}", "agent") as span_ctx:
            # Track span for nested operations
            push_span(span_ctx)

            try:
                # Add agent metadata to span
                tracer.add_artifact(
                    f"{agent_name} Input",
                    "input",
                    {"task": task, "kwargs": kwargs}
                )

                # Execute agent
                result = await original_run(self, task, **kwargs)

                # Add result to span
                tracer.add_artifact(
                    f"{agent_name} Output",
                    "output",
                    result
                )

                return result
            finally:
                pop_span()
    else:
        # Standalone mode: start new trace (backward compatibility)
        trace_id = tracer.start_trace(
            trigger_type="a2a_task",
            triggered_by=task.get("sender", "unknown") if isinstance(task, dict) else "unknown",
            metadata={
                "agent": agent_class.__name__,
                "task_type": type(task).__name__
            }
        )

        # Set context for nested calls
        if trace_id:
            set_current_trace_id(trace_id)

        try:
            with tracer.span(f"{agent_class.__name__} Execution", "agent"):
                # Existing implementation...
                result = await original_run(self, task, **kwargs)

            # Complete standalone trace
            tracer.complete_trace(
                status="completed",
                summary={"agent": agent_class.__name__}
            )

            return result
        except Exception as e:
            tracer.complete_trace(
                status="failed",
                summary={"agent": agent_class.__name__, "error": str(e)}
            )
            raise
        finally:
            clear_trace_context()
```

**Step 2: Add imports**

Add to top of decorators.py:
```python
from a2a_traced.context_propagation import (
    get_current_trace_id,
    set_current_trace_id,
    clear_trace_context,
    push_span,
    pop_span
)
```

**Step 3: Test standalone agent still works**

Run: `cd a2a_traced && python -m pytest tests/ -v`
Expected: All existing tests pass (backward compatibility maintained)

**Step 4: Commit**

```bash
git add a2a_traced/a2a_traced/decorators.py
git commit -m "feat: make traced_agent respect existing trace context

- Check for existing trace via get_current_trace_id()
- Create span only (not trace) when in workflow context
- Maintain backward compatibility for standalone agents
- Add span stack tracking for nested operations"
```

---

## Task 4: Update LangChain Callback to Respect Context

**Files:**
- Modify: `a2a_traced/a2a_traced/langchain_integration.py`

**Step 1: Import context helpers**

Add to imports:
```python
from a2a_traced.context_propagation import get_current_trace_id, set_current_trace_id
```

**Step 2: Modify on_chain_start to not start traces in workflow context**

Update the `on_chain_start` method:

```python
def on_chain_start(
    self,
    serialized: Dict[str, Any],
    inputs: Dict[str, Any],
    *,
    run_id: Any,
    parent_run_id: Optional[Any] = None,
    tags: Optional[List[str]] = None,
    metadata: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> None:
    """Capture node execution start."""
    try:
        node_name = serialized.get("name", "unknown_node") if serialized else "unknown_node"

        # Only start trace if NO workflow context exists AND this is a new run
        existing_trace = get_current_trace_id()

        if str(run_id) not in self._run_id_to_span:
            if not existing_trace:
                # Standalone mode: start new trace
                trace_id = self.trace_client.start_trace(
                    trigger_type="langchain_node",
                    triggered_by=node_name,
                    metadata={
                        "run_id": str(run_id),
                        "parent_run_id": str(parent_run_id) if parent_run_id else None,
                        "tags": tags or [],
                    }
                )
                set_current_trace_id(trace_id)

        # Enter span context for this node (works in both modes)
        span_ctx = self.trace_client.span(node_name, "node")
        span_ctx.__enter__()

        # Store span context manager for later cleanup
        self._run_id_to_span[str(run_id)] = span_ctx

        # Add input data as artifact
        self.trace_client.add_artifact(
            f"Node Input: {node_name}",
            "input",
            inputs
        )

    except Exception as e:
        logger.exception(f"Error in on_chain_start: {e}")
```

**Step 3: Test callback still works standalone**

Run: `cd a2a_traced && python examples/multi_agent/ollama_setup.py`
Expected: Ollama setup check passes

**Step 4: Commit**

```bash
git add a2a_traced/a2a_traced/langchain_integration.py
git commit -m "feat: make LangChain callback respect workflow context

- Check for existing trace before starting new one
- Only start trace in standalone mode (no workflow context)
- Node spans work in both standalone and workflow modes"
```

---

## Task 5: Update Software Dev Scenario to Use traced_workflow

**Files:**
- Modify: `a2a_traced/examples/multi_agent/scenarios/software_dev.py`

**Step 1: Import traced_workflow**

Add to imports:
```python
from a2a_traced.workflow import traced_workflow
```

**Step 2: Replace trace management code**

Replace lines 317-331 (trace setup) and 410-420 (trace completion) with:

```python
async def run_software_dev_scenario():
    """Run the software development multi-agent scenario.

    Returns:
        Dict with final results and trace data
    """
    # Setup tracing
    storage = TraceStorageBackend(db_conn=None, storage_dir="traces/software_dev_scenario")
    trace_client = TraceClient(storage)

    # Use workflow context manager for unified tracing
    async with traced_workflow(
        trace_client,
        workflow_name="Software Development Workflow",
        metadata={
            "scenario": "authentication_feature_design",
            "agents": ["coordinator", "research", "analysis", "synthesis"],
            "task": "Design user authentication for a web application"
        }
    ) as trace_id:

        print(f"Started workflow trace: {trace_id}")

        try:
            # Apply @traced_agent decorator to create traced instances
            TracedCoordinator = traced_agent(trace_client)(CoordinatorAgent)
            TracedResearch = traced_agent(trace_client)(ResearchAgent)
            TracedAnalysis = traced_agent(trace_client)(AnalysisAgent)
            TracedSynthesis = traced_agent(trace_client)(SynthesisAgent)

            # Create agent instances
            coordinator = TracedCoordinator(
                agent_id="coordinator",
                role="Workflow Coordinator",
                temperature=0.7
            )

            research = TracedResearch(
                agent_id="research",
                role="Authentication Researcher",
                temperature=0.7
            )

            analysis = TracedAnalysis(
                agent_id="analysis",
                role="Security Analyst",
                temperature=0.7
            )

            synthesis = TracedSynthesis(
                agent_id="synthesis",
                role="Implementation Planner",
                temperature=0.7
            )

            # Initial task
            task = "Design user authentication for a web application"

            # Step 1: Coordinator analyzes and delegates
            print("\n=== Step 1: Coordinator Analysis ===")
            coord_result = await coordinator.run({"task": task})
            print(f"Requirements: {coord_result['context'].get('requirements', 'N/A')}")

            # Step 2: Research authentication methods
            print("\n=== Step 2: Research Phase ===")
            research_result = await research.run({
                "task": task,
                "context": coord_result["context"]
            })
            print(f"Research: {research_result['results'].get('research', 'N/A')}")

            # Step 3: Security analysis
            print("\n=== Step 3: Security Analysis ===")
            analysis_result = await analysis.run({
                "task": task,
                "context": coord_result["context"],
                "results": research_result["results"]
            })
            print(f"Security: {analysis_result['results'].get('security', 'N/A')}")

            # Step 4: Create implementation plan
            print("\n=== Step 4: Implementation Planning ===")
            synthesis_result = await synthesis.run({
                "task": task,
                "context": coord_result["context"],
                "results": analysis_result["results"]
            })
            print(f"Plan: {synthesis_result['results'].get('implementation', 'N/A')}")

            # Step 5: Coordinator aggregates
            print("\n=== Step 5: Coordinator Aggregation ===")
            final_result = await coordinator.run({
                "task": task,
                "context": coord_result["context"],
                "results": synthesis_result["results"]
            })
            print(f"Summary: {final_result['results'].get('final_summary', 'N/A')}")

            print(f"\n✓ Workflow trace completed: {trace_id}")

            # Export to Jaeger
            print("\n=== Exporting to Jaeger ===")
            exporter = ZipkinExporter(service_name="software-dev-scenario")

            # Get all traces from storage directory
            import json
            from pathlib import Path

            storage_path = Path(storage.storage_dir)
            for trace_dir in storage_path.glob("trace_*"):
                trace_file = trace_dir / "trace.json"
                if trace_file.exists():
                    with open(trace_file, 'r') as f:
                        trace_dict = json.load(f)
                    success = exporter.send_to_jaeger(trace_dict)
                    if success:
                        print(f"✓ Exported trace {trace_dict['trace_id']} to Jaeger")
                    else:
                        print(f"✗ Failed to export trace {trace_dict['trace_id']}")

            return {
                "trace_id": trace_id,
                "final_result": final_result,
                "status": "success"
            }

        except Exception as e:
            print(f"\n✗ Workflow failed: {e}")
            raise
```

**Step 3: Test the scenario**

Run: `cd a2a_traced && make demo-multi-agent`
Expected: Scenario runs successfully, single trace in Jaeger with all agents as spans

**Step 4: Commit**

```bash
git add a2a_traced/examples/multi_agent/scenarios/software_dev.py
git commit -m "refactor: use traced_workflow in software dev scenario

- Replace manual trace management with traced_workflow
- Remove trace start/complete boilerplate
- Cleaner scenario code with same functionality"
```

---

## Task 6: Update Data Pipeline Scenario

**Files:**
- Modify: `a2a_traced/examples/multi_agent/scenarios/data_pipeline.py`

**Step 1: Apply same refactoring as Task 5**

Replace trace management code with:

```python
async def run_data_pipeline_scenario():
    """Run the data pipeline multi-agent scenario."""
    storage = TraceStorageBackend(db_conn=None, storage_dir="traces/data_pipeline_scenario")
    trace_client = TraceClient(storage)

    async with traced_workflow(
        trace_client,
        workflow_name="Data Pipeline Workflow",
        metadata={
            "scenario": "user_feedback_analysis",
            "agents": ["coordinator", "data_fetch", "data_analysis"],
            "task": "Process user feedback data from mobile app reviews"
        }
    ) as trace_id:
        # ... rest of scenario logic (no trace management code)
```

**Step 2: Test**

Run: `cd a2a_traced && python examples/multi_agent/scenarios/data_pipeline.py`
Expected: Single trace with 3 agent spans

**Step 3: Commit**

```bash
git add a2a_traced/examples/multi_agent/scenarios/data_pipeline.py
git commit -m "refactor: use traced_workflow in data pipeline scenario"
```

---

## Task 7: Update Incident Response Scenario

**Files:**
- Modify: `a2a_traced/examples/multi_agent/scenarios/incident_response.py`

**Step 1: Apply same refactoring**

Replace trace management code with:

```python
async with traced_workflow(
    trace_client,
    workflow_name="Incident Response Workflow",
    metadata={
        "scenario": "database_error_troubleshooting",
        "agents": ["coordinator", "diagnostics", "resolution"],
        "task": "Troubleshoot database connection timeout errors"
    }
) as trace_id:
    # ... scenario logic
```

**Step 2: Test all scenarios**

Run: `cd a2a_traced && make demo-multi-agent`
Expected: All 3 scenarios create unified traces

**Step 3: Commit**

```bash
git add a2a_traced/examples/multi_agent/scenarios/incident_response.py
git commit -m "refactor: use traced_workflow in incident response scenario"
```

---

## Task 8: Verify Jaeger Trace Structure

**Files:**
- None (verification task)

**Step 1: Run all scenarios**

Run: `cd a2a_traced && make demo-multi-agent`

**Step 2: Check Jaeger UI**

1. Open http://localhost:16686
2. Search for service: "software-dev-scenario"
3. Click on a trace

**Step 3: Verify trace structure**

Expected hierarchy:
```
Trace: "Software Development Workflow"
├─ CoordinatorAgent (span)
│  ├─ analyze_task (node)
│  │  └─ ChatOllama (llm)
│  └─ delegate (node)
│     └─ ChatOllama (llm)
├─ ResearchAgent (span)
│  ├─ research (node)
│  │  └─ ChatOllama (llm)
│  └─ validate (node)
│     └─ ChatOllama (llm)
├─ AnalysisAgent (span)
│  └─ analyze_security (node)
│     └─ ChatOllama (llm)
└─ SynthesisAgent (span)
   └─ synthesize (node)
      └─ ChatOllama (llm)
```

**Step 4: Verify no separate agent traces**

Search for: "CoordinatorAgent Execution"
Expected: No results (agents no longer create separate traces)

**Step 5: Take screenshot and document**

Take screenshot of unified trace structure for documentation.

---

## Task 9: Add Unit Tests for Workflow Tracing

**Files:**
- Create: `a2a_traced/tests/test_workflow.py`

**Step 1: Write test for traced_workflow**

```python
"""Tests for workflow-level tracing."""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from a2a_traced.workflow import traced_workflow
from a2a_traced.context_propagation import get_current_trace_id


@pytest.mark.asyncio
async def test_traced_workflow_sets_context():
    """Test that traced_workflow sets trace context."""
    mock_client = Mock()
    mock_client.start_trace = Mock(return_value="test_trace_123")
    mock_client.complete_trace = Mock()

    async with traced_workflow(
        mock_client,
        workflow_name="Test Workflow",
        metadata={"key": "value"}
    ) as trace_id:
        # Context should be set
        assert get_current_trace_id() == "test_trace_123"
        assert trace_id == "test_trace_123"

    # Context should be cleared after exit
    assert get_current_trace_id() is None

    # Trace should be completed
    mock_client.complete_trace.assert_called_once()


@pytest.mark.asyncio
async def test_traced_workflow_handles_errors():
    """Test that traced_workflow marks trace as failed on error."""
    mock_client = Mock()
    mock_client.start_trace = Mock(return_value="test_trace_456")
    mock_client.complete_trace = Mock()

    with pytest.raises(ValueError):
        async with traced_workflow(
            mock_client,
            workflow_name="Failing Workflow"
        ):
            raise ValueError("Test error")

    # Trace should be marked as failed
    mock_client.complete_trace.assert_called_once()
    call_args = mock_client.complete_trace.call_args
    assert call_args[1]["status"] == "failed"
    assert "Test error" in call_args[1]["summary"]["error"]


@pytest.mark.asyncio
async def test_nested_workflows_reuse_trace():
    """Test that nested workflows don't create new traces."""
    mock_client = Mock()
    mock_client.start_trace = Mock(return_value="outer_trace")
    mock_client.complete_trace = Mock()

    async with traced_workflow(
        mock_client,
        workflow_name="Outer Workflow"
    ) as outer_id:
        # Nested workflow should reuse trace
        async with traced_workflow(
            mock_client,
            workflow_name="Inner Workflow"
        ) as inner_id:
            assert inner_id == outer_id

    # Only one trace should be started
    assert mock_client.start_trace.call_count == 1
```

**Step 2: Run tests**

Run: `cd a2a_traced && python -m pytest tests/test_workflow.py -v`
Expected: All tests pass

**Step 3: Commit**

```bash
git add a2a_traced/tests/test_workflow.py
git commit -m "test: add unit tests for traced_workflow

- Test context propagation
- Test error handling and failed status
- Test nested workflow detection"
```

---

## Task 10: Update Documentation

**Files:**
- Modify: `a2a_traced/README.md`
- Create: `a2a_traced/docs/MULTI_AGENT_TRACING.md`

**Step 1: Add workflow tracing section to README**

Add section after "Agent Tracing" section:

```markdown
## Multi-Agent Workflow Tracing

For multi-agent scenarios where multiple agents collaborate on a task, use `traced_workflow` to create a unified trace:

```python
from a2a_traced import traced_agent, traced_workflow
from agent_tracer import TraceClient, TraceStorageBackend

# Setup
storage = TraceStorageBackend(db_conn=None, storage_dir="traces")
trace_client = TraceClient(storage)

# Create traced agents
TracedCoordinator = traced_agent(trace_client)(CoordinatorAgent)
TracedResearcher = traced_agent(trace_client)(ResearchAgent)

async def run_workflow():
    # Single trace for entire workflow
    async with traced_workflow(
        trace_client,
        workflow_name="Research & Analysis",
        metadata={"task": "Market research"}
    ) as trace_id:
        # All agents participate in the same trace
        coordinator = TracedCoordinator(agent_id="coord")
        researcher = TracedResearcher(agent_id="research")

        result1 = await coordinator.run(task)
        result2 = await researcher.run(task)

        return {"trace_id": trace_id, "results": [result1, result2]}
```

**Benefits:**
- Single trace spans entire workflow
- Agents appear as spans (not separate traces)
- Parent-child relationships show orchestration
- Clean scenario code (no tracing boilerplate)
```

**Step 2: Create detailed multi-agent guide**

Write comprehensive guide to `docs/MULTI_AGENT_TRACING.md` covering:
- Architecture overview
- Trace structure examples
- Jaeger visualization screenshots
- Best practices
- Troubleshooting

**Step 3: Commit**

```bash
git add a2a_traced/README.md a2a_traced/docs/MULTI_AGENT_TRACING.md
git commit -m "docs: add multi-agent workflow tracing documentation

- Update README with traced_workflow usage
- Create comprehensive MULTI_AGENT_TRACING.md guide
- Include Jaeger visualization examples"
```

---

## Success Criteria

1. ✅ Single trace per multi-agent workflow (not per agent)
2. ✅ Agents appear as spans under workflow trace
3. ✅ LangGraph nodes nest under agent spans
4. ✅ LLM calls nest under node spans
5. ✅ Clean scenario code (one `async with traced_workflow` line)
6. ✅ Backward compatibility (standalone agents still work)
7. ✅ All existing tests pass
8. ✅ New workflow tests pass
9. ✅ Jaeger shows unified trace hierarchy
10. ✅ Documentation updated

## Testing Strategy

**Unit Tests:**
- Context propagation (span stack)
- Workflow context manager
- Decorator context checking
- Callback context checking

**Integration Tests:**
- Run all 3 scenarios
- Verify single trace per scenario
- Check span hierarchy in Jaeger
- Verify agent spans have correct metadata

**Regression Tests:**
- Run existing agent_tracer tests
- Run existing a2a_traced tests
- Ensure standalone agents still work
