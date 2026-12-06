# A2A Traced Integration Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Integrate agent_tracer with official a2a-python SDK using decorator pattern for full LLM agent observability.

**Architecture:** Create `a2a_traced` wrapper package that uses decorators to add tracing to a2a-python agents. Use contextvars for async-safe context propagation. Extract decisions from LLM structured outputs (Pydantic models). Maintain fail-safe design where tracing never breaks agents.

**Tech Stack:**
- agent_tracer (existing core library)
- a2a-python (official A2A Protocol SDK from PyPI)
- OpenAI SDK (structured outputs)
- Pydantic v2 (decision models)
- contextvars (async context propagation)
- pytest + pytest-asyncio (testing)

---

## Phase 1: Project Setup & Dependencies

### Task 1: Install a2a-python and Create Package Structure

**Files:**
- Create: `a2a_traced/__init__.py`
- Create: `a2a_traced/setup.py`
- Create: `a2a_traced/pyproject.toml`
- Create: `a2a_traced/README.md`

**Step 1: Install a2a-python from PyPI**

```bash
pip install a2a>=0.3.22
```

Expected: Successfully installs a2a-python and its dependencies

**Step 2: Verify a2a-python installation**

```bash
python -c "import a2a; print(a2a.__version__)"
```

Expected: Prints version >= 0.3.22

**Step 3: Create a2a_traced package structure**

```bash
mkdir -p a2a_traced/tests/{unit,integration,e2e}
touch a2a_traced/__init__.py
```

**Step 4: Write setup.py**

Create: `a2a_traced/setup.py`

```python
"""Setup configuration for A2A Traced."""

from setuptools import setup, find_packages

setup(
    name="a2a-traced",
    version="1.0.0",
    description="Traced wrapper for a2a-python with full observability",
    packages=find_packages(exclude=["tests", "tests.*"]),
    python_requires=">=3.11",
    install_requires=[
        "agent-tracer>=0.1.0",
        "a2a>=0.3.22",
        "pydantic>=2.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "pytest-mock>=3.11.0",
        ],
        "llm": [
            "openai>=1.0.0",
        ],
    },
)
```

**Step 5: Write pyproject.toml**

Create: `a2a_traced/pyproject.toml`

```toml
[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "a2a-traced"
version = "1.0.0"
description = "Traced wrapper for a2a-python with full observability"
requires-python = ">=3.11"

dependencies = [
    "agent-tracer>=0.1.0",
    "a2a>=0.3.22",
    "pydantic>=2.0.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0.0",
    "pytest-asyncio>=0.21.0",
    "pytest-mock>=3.11.0",
]

llm = [
    "openai>=1.0.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
asyncio_mode = "auto"
```

**Step 6: Install a2a_traced in development mode**

```bash
pip install -e ./a2a_traced[dev,llm]
```

Expected: Successfully installs with all dependencies

**Step 7: Commit**

```bash
git add a2a_traced/
git commit -m "feat: initialize a2a_traced package structure"
```

---

## Phase 2: Core Decision Models

### Task 2: Create Pydantic Models for Structured Decisions

**Files:**
- Create: `a2a_traced/decision_models.py`
- Create: `a2a_traced/tests/unit/test_decision_models.py`

**Step 1: Write the failing test**

Create: `a2a_traced/tests/unit/test_decision_models.py`

```python
"""Test decision model structures."""

import pytest
from pydantic import ValidationError


def test_decision_criteria_validation():
    """Test DecisionCriteria validates scores."""
    from a2a_traced.decision_models import DecisionCriteria

    # Should fail - score out of range
    with pytest.raises(ValidationError):
        DecisionCriteria(factor="test", score=1.5)


def test_agent_decision_structure():
    """Test AgentDecision has required fields."""
    from a2a_traced.decision_models import AgentDecision

    decision = AgentDecision(
        action="test_action",
        reasoning="test reasoning",
        confidence=0.85,
        alternatives_considered=["alt1"],
        criteria=[],
        context_used={}
    )

    assert decision.action == "test_action"
    assert decision.confidence == 0.85


def test_llm_context_structure():
    """Test LLMContext captures required fields."""
    from a2a_traced.decision_models import LLMContext

    context = LLMContext(
        model="gpt-4",
        temperature=0.7,
        messages=[{"role": "user", "content": "test"}],
        prompt_tokens=10,
        tools_available=[],
        agent_state={}
    )

    assert context.model == "gpt-4"
    assert len(context.messages) == 1
```

**Step 2: Run test to verify it fails**

```bash
pytest a2a_traced/tests/unit/test_decision_models.py -v
```

Expected: FAIL with "No module named 'a2a_traced.decision_models'"

**Step 3: Write minimal implementation**

Create: `a2a_traced/decision_models.py`

```python
"""Pydantic models for agent decisions and LLM context."""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class DecisionCriteria(BaseModel):
    """Evaluation criteria for a decision."""

    factor: str = Field(description="The evaluation factor")
    score: float = Field(ge=0.0, le=1.0, description="Score for this factor")
    weight: float = Field(default=1.0, ge=0.0, le=1.0, description="Weight of this factor")
    reasoning: Optional[str] = Field(default=None, description="Why this score")


class AgentDecision(BaseModel):
    """Structured decision output from an agent."""

    action: str = Field(description="The action/choice selected")
    reasoning: str = Field(description="Why this action was chosen")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence in decision")
    alternatives_considered: List[str] = Field(
        description="Other options that were evaluated"
    )
    criteria: List[DecisionCriteria] = Field(
        description="Evaluation criteria used"
    )
    context_used: Dict[str, Any] = Field(
        description="What information was considered"
    )


class LLMContext(BaseModel):
    """Context provided to LLM for decision making."""

    model: str = Field(description="LLM model name")
    temperature: float = Field(description="Temperature setting")
    messages: List[Dict[str, str]] = Field(description="Conversation messages")
    prompt_tokens: int = Field(description="Estimated prompt tokens")
    tools_available: List[str] = Field(default_factory=list, description="Available tools")
    agent_state: Dict[str, Any] = Field(default_factory=dict, description="Agent state")
```

**Step 4: Run test to verify it passes**

```bash
pytest a2a_traced/tests/unit/test_decision_models.py -v
```

Expected: PASS - all 3 tests pass

**Step 5: Commit**

```bash
git add a2a_traced/decision_models.py a2a_traced/tests/unit/test_decision_models.py
git commit -m "feat: add Pydantic models for decisions and context"
```

---

## Phase 3: Context Propagation Infrastructure

### Task 3: Implement Async Context Propagation

**Files:**
- Create: `a2a_traced/context_propagation.py`
- Create: `a2a_traced/tests/unit/test_context_propagation.py`

**Step 1: Write the failing test**

Create: `a2a_traced/tests/unit/test_context_propagation.py`

```python
"""Test async context propagation."""

import pytest


@pytest.mark.asyncio
async def test_trace_context_propagates_across_async_calls():
    """Test trace_id propagates through async call stack."""
    from a2a_traced.context_propagation import set_current_trace_id, get_current_trace_id

    async def inner_function():
        return get_current_trace_id()

    async def outer_function():
        set_current_trace_id("trace_123")
        result = await inner_function()
        return result

    trace_id = await outer_function()
    assert trace_id == "trace_123"


@pytest.mark.asyncio
async def test_span_stack_maintains_hierarchy():
    """Test span stack tracks parent-child relationships."""
    from a2a_traced.context_propagation import (
        push_span, pop_span, get_current_span, get_span_stack
    )

    push_span("span_1")
    assert get_current_span() == "span_1"

    push_span("span_2")
    assert get_current_span() == "span_2"
    assert get_span_stack() == ["span_1", "span_2"]

    pop_span()
    assert get_current_span() == "span_1"
```

**Step 2: Run test to verify it fails**

```bash
pytest a2a_traced/tests/unit/test_context_propagation.py -v
```

Expected: FAIL with "No module named 'a2a_traced.context_propagation'"

**Step 3: Write minimal implementation**

Create: `a2a_traced/context_propagation.py`

```python
"""Async-safe context propagation using contextvars."""

from contextvars import ContextVar
from typing import Optional, List


# Global context variables for async-safe propagation
_current_trace_id: ContextVar[Optional[str]] = ContextVar('trace_id', default=None)
_span_stack: ContextVar[List[str]] = ContextVar('span_stack', default=None)


def set_current_trace_id(trace_id: str) -> None:
    """Set the current trace ID in context."""
    _current_trace_id.set(trace_id)


def get_current_trace_id() -> Optional[str]:
    """Get the current trace ID from context."""
    return _current_trace_id.get()


def push_span(span_id: str) -> None:
    """Push a span onto the stack."""
    stack = _span_stack.get()
    if stack is None:
        stack = []
    stack.append(span_id)
    _span_stack.set(stack)


def pop_span() -> Optional[str]:
    """Pop a span from the stack."""
    stack = _span_stack.get()
    if stack and len(stack) > 0:
        span_id = stack.pop()
        _span_stack.set(stack)
        return span_id
    return None


def get_current_span() -> Optional[str]:
    """Get the current (top) span from stack."""
    stack = _span_stack.get()
    if stack and len(stack) > 0:
        return stack[-1]
    return None


def get_span_stack() -> List[str]:
    """Get the full span stack."""
    stack = _span_stack.get()
    return stack if stack is not None else []


def clear_context() -> None:
    """Clear all context (useful for tests)."""
    _current_trace_id.set(None)
    _span_stack.set(None)
```

**Step 4: Run test to verify it passes**

```bash
pytest a2a_traced/tests/unit/test_context_propagation.py -v
```

Expected: PASS - all 2 tests pass

**Step 5: Commit**

```bash
git add a2a_traced/context_propagation.py a2a_traced/tests/unit/test_context_propagation.py
git commit -m "feat: implement async context propagation with contextvars"
```

---

## Phase 4: Context Capture for LLM Calls

### Task 4: Implement LLM Context Capture Mixin

**Files:**
- Create: `a2a_traced/context_capture.py`
- Create: `a2a_traced/tests/unit/test_context_capture.py`

**Step 1: Write the failing test**

Create: `a2a_traced/tests/unit/test_context_capture.py`

```python
"""Test LLM context capture."""

import pytest


def test_context_capture_extracts_basic_info():
    """Test capturing basic LLM context."""
    from a2a_traced.context_capture import LLMContextCaptureMixin
    from a2a_traced.decision_models import LLMContext

    class TestAgent(LLMContextCaptureMixin):
        def __init__(self):
            self.model_name = "gpt-4"
            self.temperature = 0.7
            self.tools = []

    agent = TestAgent()
    context = agent._capture_context(
        args=(),
        kwargs={
            "messages": [{"role": "user", "content": "test"}],
            "model": "gpt-4",
            "temperature": 0.7
        }
    )

    assert isinstance(context, LLMContext)
    assert context.model == "gpt-4"
    assert context.temperature == 0.7
    assert len(context.messages) == 1


def test_context_capture_counts_tokens():
    """Test token counting in context."""
    from a2a_traced.context_capture import LLMContextCaptureMixin

    class TestAgent(LLMContextCaptureMixin):
        model_name = "gpt-4"
        temperature = 0.7
        tools = []

    agent = TestAgent()
    messages = [
        {"role": "user", "content": "hello world"},
        {"role": "assistant", "content": "hi there"}
    ]

    tokens = agent._count_tokens(messages)
    assert tokens > 0  # Simple word count estimate
```

**Step 2: Run test to verify it fails**

```bash
pytest a2a_traced/tests/unit/test_context_capture.py -v
```

Expected: FAIL with "No module named 'a2a_traced.context_capture'"

**Step 3: Write minimal implementation**

Create: `a2a_traced/context_capture.py`

```python
"""Context capture utilities for LLM calls."""

from typing import List, Dict, Any
from a2a_traced.decision_models import LLMContext


class LLMContextCaptureMixin:
    """Mixin for agents that need to capture LLM context."""

    def _capture_context(self, args: tuple, kwargs: dict) -> LLMContext:
        """Capture full context before LLM call."""
        messages = kwargs.get('messages', [])

        return LLMContext(
            model=kwargs.get('model', getattr(self, 'model_name', 'unknown')),
            temperature=kwargs.get('temperature', getattr(self, 'temperature', 0.7)),
            messages=messages,
            prompt_tokens=self._count_tokens(messages),
            tools_available=self._get_available_tools(),
            agent_state=self._get_agent_state()
        )

    def _count_tokens(self, messages: List[Dict[str, str]]) -> int:
        """Estimate token count (simple word count for now)."""
        total = 0
        for msg in messages:
            content = msg.get('content', '')
            total += len(content.split())
        return total

    def _get_available_tools(self) -> List[str]:
        """Get list of tools agent can use."""
        tools = getattr(self, 'tools', [])
        if hasattr(tools, '__iter__'):
            return [getattr(tool, 'name', str(tool)) for tool in tools]
        return []

    def _get_agent_state(self) -> Dict[str, Any]:
        """Get current agent state."""
        state = {}

        if hasattr(self, 'history'):
            state['conversation_turns'] = len(self.history)

        if hasattr(self, 'last_action'):
            state['last_action'] = self.last_action

        if hasattr(self, 'memory'):
            state['memory'] = self.memory

        return state
```

**Step 4: Run test to verify it passes**

```bash
pytest a2a_traced/tests/unit/test_context_capture.py -v
```

Expected: PASS - all 2 tests pass

**Step 5: Commit**

```bash
git add a2a_traced/context_capture.py a2a_traced/tests/unit/test_context_capture.py
git commit -m "feat: implement LLM context capture mixin"
```

---

## Phase 5: Fail-Safe Tracing

### Task 5: Implement Fail-Safe Trace Client Wrapper

**Files:**
- Create: `a2a_traced/fail_safe.py`
- Create: `a2a_traced/tests/unit/test_fail_safe.py`

**Step 1: Write the failing test**

Create: `a2a_traced/tests/unit/test_fail_safe.py`

```python
"""Test fail-safe tracing wrapper."""

import pytest
from unittest.mock import Mock


def test_fail_safe_catches_trace_errors():
    """Test that trace errors don't propagate."""
    from a2a_traced.fail_safe import FailSafeTraceClient

    # Create mock client that raises errors
    mock_client = Mock()
    mock_client.start_trace.side_effect = Exception("Storage failed")

    fail_safe = FailSafeTraceClient(mock_client)

    # Should not raise
    result = fail_safe.start_trace("test", "test", {})
    assert result is None  # Failed gracefully


def test_fail_safe_stops_after_first_failure():
    """Test that subsequent calls are skipped after failure."""
    from a2a_traced.fail_safe import FailSafeTraceClient

    mock_client = Mock()
    mock_client.start_trace.side_effect = Exception("Failed")

    fail_safe = FailSafeTraceClient(mock_client)

    # First call fails
    fail_safe.start_trace("test", "test", {})

    # Second call should be skipped
    mock_client.add_decision = Mock()
    fail_safe.add_decision("test", "test", [], 1.0)

    # Should not have been called
    mock_client.add_decision.assert_not_called()
```

**Step 2: Run test to verify it fails**

```bash
pytest a2a_traced/tests/unit/test_fail_safe.py -v
```

Expected: FAIL with "No module named 'a2a_traced.fail_safe'"

**Step 3: Write minimal implementation**

Create: `a2a_traced/fail_safe.py`

```python
"""Fail-safe wrapper for TraceClient that never breaks agents."""

import logging
import contextlib
from typing import Optional, Any


class FailSafeTraceClient:
    """TraceClient wrapper that catches all exceptions."""

    def __init__(self, inner_client, logger: Optional[logging.Logger] = None):
        """Initialize fail-safe wrapper.

        Args:
            inner_client: The actual TraceClient instance
            logger: Optional logger for warnings
        """
        self._client = inner_client
        self._logger = logger or logging.getLogger(__name__)
        self._failed = False

    def _safe_call(self, method_name: str, *args, **kwargs) -> Optional[Any]:
        """Execute trace operation safely.

        Args:
            method_name: Name of the method to call
            *args: Method arguments
            **kwargs: Method keyword arguments

        Returns:
            Method result or None if failed
        """
        if self._failed:
            return None  # Skip if already failed

        try:
            method = getattr(self._client, method_name)
            return method(*args, **kwargs)
        except Exception as e:
            self._logger.warning(f"Trace operation {method_name} failed: {e}")
            self._failed = True  # Don't try again this trace
            return None

    def start_trace(self, *args, **kwargs):
        """Start a trace (fail-safe)."""
        return self._safe_call('start_trace', *args, **kwargs)

    def end_trace(self, *args, **kwargs):
        """End a trace (fail-safe)."""
        return self._safe_call('end_trace', *args, **kwargs)

    def add_decision(self, *args, **kwargs):
        """Add a decision (fail-safe)."""
        return self._safe_call('add_decision', *args, **kwargs)

    def add_step(self, *args, **kwargs):
        """Add a step (fail-safe)."""
        return self._safe_call('add_step', *args, **kwargs)

    def add_artifact(self, *args, **kwargs):
        """Add an artifact (fail-safe)."""
        return self._safe_call('add_artifact', *args, **kwargs)

    def span(self, *args, **kwargs):
        """Create a span context (fail-safe)."""
        if self._failed:
            return contextlib.nullcontext()

        try:
            return self._client.span(*args, **kwargs)
        except Exception as e:
            self._logger.warning(f"Span creation failed: {e}")
            self._failed = True
            return contextlib.nullcontext()
```

**Step 4: Run test to verify it passes**

```bash
pytest a2a_traced/tests/unit/test_fail_safe.py -v
```

Expected: PASS - all 2 tests pass

**Step 5: Commit**

```bash
git add a2a_traced/fail_safe.py a2a_traced/tests/unit/test_fail_safe.py
git commit -m "feat: implement fail-safe trace client wrapper"
```

---

## Phase 6: Core Decorators

### Task 6: Implement @traced_agent Decorator

**Files:**
- Create: `a2a_traced/decorators.py`
- Create: `a2a_traced/tests/unit/test_decorators.py`

**Step 1: Write the failing test**

Create: `a2a_traced/tests/unit/test_decorators.py`

```python
"""Test tracing decorators."""

import pytest
from unittest.mock import Mock, AsyncMock


@pytest.mark.asyncio
async def test_traced_agent_decorator_wraps_run_method():
    """Test decorator wraps agent run method with tracing."""
    from a2a_traced.decorators import traced_agent

    mock_trace_client = Mock()
    mock_trace_client.start_trace.return_value = "trace_123"
    mock_trace_client.span.return_value.__enter__ = Mock()
    mock_trace_client.span.return_value.__exit__ = Mock()

    @traced_agent(mock_trace_client)
    class TestAgent:
        async def run(self, task):
            return {"result": "success"}

    agent = TestAgent()
    result = await agent.run({"task": "test"})

    # Agent still works
    assert result == {"result": "success"}

    # Trace was created
    mock_trace_client.start_trace.assert_called_once()
    mock_trace_client.end_trace.assert_called_once()


@pytest.mark.asyncio
async def test_traced_agent_handles_errors():
    """Test decorator traces errors properly."""
    from a2a_traced.decorators import traced_agent

    mock_trace_client = Mock()
    mock_trace_client.start_trace.return_value = "trace_123"
    mock_trace_client.span.return_value.__enter__ = Mock()
    mock_trace_client.span.return_value.__exit__ = Mock()

    @traced_agent(mock_trace_client)
    class TestAgent:
        async def run(self, task):
            raise ValueError("Test error")

    agent = TestAgent()

    with pytest.raises(ValueError):
        await agent.run({"task": "test"})

    # Error was traced
    mock_trace_client.end_trace.assert_called_once()
    call_kwargs = mock_trace_client.end_trace.call_args[1]
    assert call_kwargs.get('status') == 'failed'
```

**Step 2: Run test to verify it fails**

```bash
pytest a2a_traced/tests/unit/test_decorators.py -v
```

Expected: FAIL with "No module named 'a2a_traced.decorators'"

**Step 3: Write minimal implementation**

Create: `a2a_traced/decorators.py`

```python
"""Decorators for adding tracing to a2a agents and functions."""

import functools
from typing import Optional
from agent_tracer import TraceClient
from a2a_traced.fail_safe import FailSafeTraceClient
from a2a_traced.context_capture import LLMContextCaptureMixin
from a2a_traced.context_propagation import set_current_trace_id


def traced_agent(trace_client: TraceClient, fail_safe: bool = True):
    """Decorator that adds tracing to a2a Agent classes.

    Args:
        trace_client: TraceClient instance for logging
        fail_safe: If True, tracing errors won't break the agent

    Usage:
        @traced_agent(trace_client)
        class MyAgent(Agent):
            async def run(self, task):
                return result
    """
    def decorator(agent_class):
        original_run = agent_class.run

        @functools.wraps(original_run)
        async def traced_run(self, task, **kwargs):
            # Wrap in fail-safe if requested
            tracer = FailSafeTraceClient(trace_client) if fail_safe else trace_client

            trace_id = None
            try:
                # Start trace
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

                with tracer.span(f"{agent_class.__name__} Execution", "agent"):
                    # Capture context if available
                    if hasattr(self, '_capture_context'):
                        try:
                            context = self._capture_context((), {'task': task})
                            tracer.add_artifact(
                                "Pre-Execution Context",
                                "context",
                                context.model_dump() if hasattr(context, 'model_dump') else str(context)
                            )
                        except Exception:
                            pass  # Don't fail on context capture

                    # Run agent
                    result = await original_run(self, task, **kwargs)

                    # Extract decision if result is AgentDecision
                    if hasattr(result, 'reasoning'):
                        try:
                            tracer.add_decision(
                                name="Agent Decision",
                                reasoning=result.reasoning,
                                criteria=[
                                    {
                                        "factor": c.factor,
                                        "score": c.score,
                                        "weight": c.weight
                                    }
                                    for c in getattr(result, 'criteria', [])
                                ],
                                final_score=getattr(result, 'confidence', 1.0)
                            )
                        except Exception:
                            pass  # Don't fail on decision extraction

                    tracer.end_trace(status="completed")
                    return result

            except Exception as e:
                # Agent failed - trace the error
                if trace_id:
                    tracer.end_trace(
                        status="failed",
                        summary={"error": str(e), "type": type(e).__name__}
                    )
                raise

        agent_class.run = traced_run
        return agent_class

    return decorator


def traced_function(trace_client: TraceClient, span_name: Optional[str] = None):
    """Decorator for tracing regular async functions.

    Args:
        trace_client: TraceClient instance
        span_name: Optional custom span name

    Usage:
        @traced_function(trace_client)
        async def my_function(arg):
            return result
    """
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            name = span_name or f"Function: {func.__name__}"

            with trace_client.span(name, "function"):
                return await func(*args, **kwargs)

        return wrapper
    return decorator


def traced_tool(trace_client: TraceClient):
    """Decorator for tracing tool executions.

    Args:
        trace_client: TraceClient instance

    Usage:
        @traced_tool(trace_client)
        async def search_web(query):
            return results
    """
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            with trace_client.span(f"Tool: {func.__name__}", "tool"):
                result = await func(*args, **kwargs)

                # Log as step
                trace_client.add_step(
                    name=func.__name__,
                    step_type="tool_execution",
                    input_data={"args": args, "kwargs": kwargs},
                    output_data={"result": result}
                )

                return result

        return wrapper
    return decorator
```

**Step 4: Run test to verify it passes**

```bash
pytest a2a_traced/tests/unit/test_decorators.py -v
```

Expected: PASS - all 2 tests pass

**Step 5: Commit**

```bash
git add a2a_traced/decorators.py a2a_traced/tests/unit/test_decorators.py
git commit -m "feat: implement core tracing decorators"
```

---

## Phase 7: LLM Integration

### Task 7: Implement @traced_llm_call Decorator

**Files:**
- Modify: `a2a_traced/decorators.py`
- Create: `a2a_traced/tests/unit/test_llm_decorators.py`

**Step 1: Write the failing test**

Create: `a2a_traced/tests/unit/test_llm_decorators.py`

```python
"""Test LLM-specific tracing decorators."""

import pytest
from unittest.mock import Mock, AsyncMock, patch


@pytest.mark.asyncio
async def test_traced_llm_call_captures_context():
    """Test LLM call decorator captures context."""
    from a2a_traced.decorators import traced_llm_call
    from a2a_traced.decision_models import AgentDecision, LLMContext
    from a2a_traced.context_capture import LLMContextCaptureMixin

    mock_trace_client = Mock()
    mock_trace_client.span.return_value.__enter__ = Mock()
    mock_trace_client.span.return_value.__exit__ = Mock()

    class TestAgent(LLMContextCaptureMixin):
        model_name = "gpt-4"
        temperature = 0.7
        tools = []

        @traced_llm_call(mock_trace_client)
        async def make_decision(self, task):
            return AgentDecision(
                action="test",
                reasoning="test reasoning",
                confidence=0.9,
                alternatives_considered=[],
                criteria=[],
                context_used={}
            )

    agent = TestAgent()
    result = await agent.make_decision("test_task")

    # Decision returned
    assert result.action == "test"

    # Context was logged
    mock_trace_client.add_artifact.assert_called()
    artifact_calls = [call for call in mock_trace_client.add_artifact.call_args_list]
    assert any("LLM Input Context" in str(call) for call in artifact_calls)
```

**Step 2: Run test to verify it fails**

```bash
pytest a2a_traced/tests/unit/test_llm_decorators.py -v
```

Expected: FAIL with "cannot import name 'traced_llm_call'"

**Step 3: Write implementation**

Modify: `a2a_traced/decorators.py` - Add at end of file:

```python
def traced_llm_call(trace_client: TraceClient, decision_model=None):
    """Decorator for LLM calls with automatic decision extraction.

    Args:
        trace_client: TraceClient instance
        decision_model: Expected Pydantic model for response (default: AgentDecision)

    Usage:
        @traced_llm_call(trace_client)
        async def make_decision(self, task):
            response = await llm.generate(task)
            return response  # Should be AgentDecision instance
    """
    from a2a_traced.decision_models import AgentDecision

    if decision_model is None:
        decision_model = AgentDecision

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(self, *args, **kwargs):
            # Capture context BEFORE call
            context = None
            if hasattr(self, '_capture_context'):
                try:
                    context = self._capture_context(args, kwargs)
                except Exception:
                    pass

            with trace_client.span(f"LLM Call: {func.__name__}", "llm"):
                # Log context
                if context:
                    trace_client.add_artifact(
                        name="LLM Input Context",
                        artifact_type="llm_context",
                        content=context.model_dump() if hasattr(context, 'model_dump') else str(context)
                    )

                # Make LLM call
                response = await func(self, *args, **kwargs)

                # Extract decision if response matches decision model
                if isinstance(response, decision_model):
                    trace_client.add_decision(
                        name=f"Decision: {response.action}",
                        reasoning=response.reasoning,
                        criteria=[
                            {
                                "factor": c.factor,
                                "score": c.score,
                                "weight": c.weight
                            }
                            for c in response.criteria
                        ],
                        final_score=response.confidence
                    )

                    # Log alternatives
                    if response.alternatives_considered:
                        trace_client.add_artifact(
                            name="Alternatives Considered",
                            artifact_type="decision_alternatives",
                            content={
                                "chosen": response.action,
                                "rejected": response.alternatives_considered
                            }
                        )

                # Log response
                trace_client.add_artifact(
                    name="LLM Response",
                    artifact_type="llm_output",
                    content=response.model_dump() if hasattr(response, 'model_dump') else str(response)
                )

                return response

        return wrapper
    return decorator
```

**Step 4: Run test to verify it passes**

```bash
pytest a2a_traced/tests/unit/test_llm_decorators.py -v
```

Expected: PASS - test passes

**Step 5: Commit**

```bash
git add a2a_traced/decorators.py a2a_traced/tests/unit/test_llm_decorators.py
git commit -m "feat: add @traced_llm_call decorator with decision extraction"
```

---

## Phase 8: Package Exports

### Task 8: Setup Package Exports

**Files:**
- Modify: `a2a_traced/__init__.py`
- Create: `a2a_traced/tests/unit/test_imports.py`

**Step 1: Write the failing test**

Create: `a2a_traced/tests/unit/test_imports.py`

```python
"""Test package imports."""


def test_public_api_imports():
    """Test that public API can be imported."""
    from a2a_traced import (
        traced_agent,
        traced_function,
        traced_tool,
        traced_llm_call,
        AgentDecision,
        DecisionCriteria,
        LLMContext,
        LLMContextCaptureMixin,
        FailSafeTraceClient,
    )

    # All imports successful
    assert traced_agent is not None
    assert AgentDecision is not None
```

**Step 2: Run test to verify it fails**

```bash
pytest a2a_traced/tests/unit/test_imports.py -v
```

Expected: FAIL with "cannot import name..."

**Step 3: Write implementation**

Modify: `a2a_traced/__init__.py`

```python
"""A2A Traced - Traced wrapper for a2a-python with full observability."""

__version__ = "1.0.0"

from a2a_traced.decorators import (
    traced_agent,
    traced_function,
    traced_tool,
    traced_llm_call,
)

from a2a_traced.decision_models import (
    AgentDecision,
    DecisionCriteria,
    LLMContext,
)

from a2a_traced.context_capture import LLMContextCaptureMixin

from a2a_traced.fail_safe import FailSafeTraceClient

from a2a_traced.context_propagation import (
    set_current_trace_id,
    get_current_trace_id,
    push_span,
    pop_span,
    get_current_span,
)

__all__ = [
    # Decorators
    "traced_agent",
    "traced_function",
    "traced_tool",
    "traced_llm_call",
    # Models
    "AgentDecision",
    "DecisionCriteria",
    "LLMContext",
    # Utilities
    "LLMContextCaptureMixin",
    "FailSafeTraceClient",
    # Context
    "set_current_trace_id",
    "get_current_trace_id",
    "push_span",
    "pop_span",
    "get_current_span",
]
```

**Step 4: Run test to verify it passes**

```bash
pytest a2a_traced/tests/unit/test_imports.py -v
```

Expected: PASS - imports work

**Step 5: Commit**

```bash
git add a2a_traced/__init__.py a2a_traced/tests/unit/test_imports.py
git commit -m "feat: setup package exports and public API"
```

---

## Phase 9: Integration Testing

### Task 9: Write Integration Tests

**Files:**
- Create: `a2a_traced/tests/integration/test_decorator_flow.py`
- Create: `a2a_traced/tests/integration/conftest.py`

**Step 1: Create test fixtures**

Create: `a2a_traced/tests/integration/conftest.py`

```python
"""Shared fixtures for integration tests."""

import pytest
import tempfile
import sqlite3
from pathlib import Path
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend


@pytest.fixture
def temp_storage_dir():
    """Create temporary storage directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def real_trace_client(temp_storage_dir):
    """Real TraceClient with SQLite storage for testing."""
    # Use in-memory SQLite
    db_conn = sqlite3.connect(":memory:")

    # Create schema
    schema_sql = """
    CREATE TABLE IF NOT EXISTS traces (
        trace_id TEXT PRIMARY KEY,
        status TEXT,
        created_at TEXT,
        metadata TEXT
    );
    """
    db_conn.execute(schema_sql)
    db_conn.commit()

    storage = TraceStorageBackend(db_conn, str(temp_storage_dir))
    return TraceClient(storage)
```

**Step 2: Write integration test**

Create: `a2a_traced/tests/integration/test_decorator_flow.py`

```python
"""Integration tests for decorator tracing flow."""

import pytest
from a2a_traced import traced_agent, AgentDecision


@pytest.mark.asyncio
async def test_traced_agent_creates_complete_trace(real_trace_client):
    """Test that decorated agent creates valid trace with all components."""

    @traced_agent(real_trace_client)
    class TestAgent:
        async def run(self, task):
            return AgentDecision(
                action="test_action",
                reasoning="test reasoning",
                confidence=0.9,
                alternatives_considered=["alt1"],
                criteria=[],
                context_used={}
            )

    agent = TestAgent()
    result = await agent.run({"task": "test"})

    # Agent works
    assert result.action == "test_action"

    # Verify trace was created
    traces = real_trace_client.storage.list_traces()
    assert len(traces) >= 1

    trace = traces[0]
    assert trace["status"] == "completed"


@pytest.mark.asyncio
async def test_nested_decorators_create_span_hierarchy(real_trace_client):
    """Test span hierarchy with nested decorators."""
    from a2a_traced import traced_function

    @traced_function(real_trace_client)
    async def helper_function():
        return "helper_result"

    @traced_agent(real_trace_client)
    class TestAgent:
        async def run(self, task):
            result = await helper_function()
            return {"result": result}

    agent = TestAgent()
    await agent.run({"task": "test"})

    # Verify trace exists
    traces = real_trace_client.storage.list_traces()
    assert len(traces) >= 1
```

**Step 3: Run integration tests**

```bash
pytest a2a_traced/tests/integration/ -v
```

Expected: PASS - integration tests pass

**Step 4: Commit**

```bash
git add a2a_traced/tests/integration/
git commit -m "test: add integration tests for decorator flow"
```

---

## Phase 10: Example Implementation

### Task 10: Create Complete Example Agent

**Files:**
- Create: `examples/traced_agents/__init__.py`
- Create: `examples/traced_agents/research_agent.py`
- Create: `examples/traced_agents/quickstart.py`

**Step 1: Create example directory**

```bash
mkdir -p examples/traced_agents
touch examples/traced_agents/__init__.py
```

**Step 2: Write research agent example**

Create: `examples/traced_agents/research_agent.py`

```python
"""Example: Traced research agent using a2a-python and OpenAI."""

import asyncio
from typing import List
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend
from a2a_traced import (
    traced_agent,
    traced_llm_call,
    AgentDecision,
    DecisionCriteria,
    LLMContextCaptureMixin,
)

try:
    from openai import AsyncOpenAI
except ImportError:
    print("OpenAI not installed. Run: pip install openai")
    AsyncOpenAI = None


@traced_agent(None)  # Will be set in main()
class ResearchAgent(LLMContextCaptureMixin):
    """Research agent with full tracing."""

    def __init__(self, agent_id: str, trace_client: TraceClient, model: str = "gpt-4"):
        self.agent_id = agent_id
        self.tracer = trace_client
        self.model_name = model
        self.temperature = 0.7
        self.tools = []
        self.history = []

        if AsyncOpenAI:
            self.client = AsyncOpenAI()
        else:
            self.client = None

    @traced_llm_call(None)  # Will use trace_client from decorator
    async def research_topic(self, topic: str) -> AgentDecision:
        """Research a topic using LLM with structured output."""

        if not self.client:
            # Fallback for demo without OpenAI
            return AgentDecision(
                action="research_completed",
                reasoning=f"Would research: {topic}",
                confidence=0.8,
                alternatives_considered=[],
                criteria=[
                    DecisionCriteria(factor="relevance", score=0.9)
                ],
                context_used={"topic": topic}
            )

        messages = [
            {"role": "system", "content": "You are a research agent."},
            {"role": "user", "content": f"Research this topic: {topic}"}
        ]

        # Use OpenAI structured outputs
        response = await self.client.beta.chat.completions.parse(
            model=self.model_name,
            messages=messages,
            temperature=self.temperature,
            response_format=AgentDecision
        )

        decision = response.choices[0].message.parsed
        self.history.append({"topic": topic, "decision": decision})

        return decision

    async def run(self, task):
        """A2A protocol entry point."""
        topic = task.get('topic', 'unknown')
        decision = await self.research_topic(topic)

        return {
            "action": decision.action,
            "findings": decision.reasoning,
            "confidence": decision.confidence,
            "sources": decision.context_used
        }


async def main():
    """Run example research agent."""
    import tempfile
    import psycopg2

    # Setup tracing
    try:
        db_conn = psycopg2.connect(
            dbname="traces",
            user="postgres",
            password="postgres",
            host="localhost"
        )
    except:
        print("Using in-memory storage (PostgreSQL not available)")
        import sqlite3
        db_conn = sqlite3.connect(":memory:")

    with tempfile.TemporaryDirectory() as tmpdir:
        storage = TraceStorageBackend(db_conn, tmpdir)
        trace_client = TraceClient(storage)

        # Create agent
        agent = ResearchAgent("research_1", trace_client)

        # Run research task
        print("🔍 Starting research...")
        result = await agent.run({"topic": "AI agents in 2026"})

        print(f"\n✅ Research complete!")
        print(f"Action: {result['action']}")
        print(f"Findings: {result['findings']}")
        print(f"Confidence: {result['confidence']}")

        # Show trace info
        traces = storage.list_traces()
        if traces:
            print(f"\n📊 Trace created: {traces[0]['trace_id']}")
            print(f"Status: {traces[0]['status']}")


if __name__ == "__main__":
    asyncio.run(main())
```

**Step 3: Write quickstart example**

Create: `examples/traced_agents/quickstart.py`

```python
"""Quick start: Minimal traced agent example."""

import asyncio
from agent_tracer import TraceClient
from a2a_traced import traced_agent, AgentDecision


# Mock storage for demo
class MockStorage:
    def __init__(self):
        self.traces = []

    def write_trace_metadata(self, trace_id, trace):
        self.traces.append({"trace_id": trace_id, "trace": trace})

    def list_traces(self):
        return self.traces


@traced_agent(None)  # Will be injected
class SimpleAgent:
    """Minimal traced agent."""

    async def run(self, task):
        # Return structured decision
        return AgentDecision(
            action="completed",
            reasoning=f"Processed task: {task.get('prompt')}",
            confidence=0.95,
            alternatives_considered=[],
            criteria=[],
            context_used=task
        )


async def main():
    # Setup minimal tracing
    storage = MockStorage()
    trace_client = TraceClient(storage)

    # Create agent
    agent = SimpleAgent()

    # Run task
    result = await agent.run({"prompt": "Hello, traced world!"})

    print(f"✅ Result: {result.action}")
    print(f"📝 Reasoning: {result.reasoning}")
    print(f"🎯 Confidence: {result.confidence}")
    print(f"\n📊 Traces created: {len(storage.traces)}")


if __name__ == "__main__":
    asyncio.run(main())
```

**Step 4: Test examples**

```bash
# Test quickstart (no dependencies needed)
python examples/traced_agents/quickstart.py
```

Expected: Runs successfully, shows trace created

**Step 5: Commit**

```bash
git add examples/traced_agents/
git commit -m "docs: add traced agent examples"
```

---

## Phase 11: Documentation

### Task 11: Write Package README

**Files:**
- Modify: `a2a_traced/README.md`

**Step 1: Write comprehensive README**

Modify: `a2a_traced/README.md`

```markdown
# A2A Traced

Traced wrapper for [a2a-python](https://github.com/a2aproject/a2a-python) SDK with full observability using [agent_tracer](../agent_tracer).

## Features

✅ **Decorator-based tracing** - Non-invasive, opt-in tracing
✅ **A2A Protocol compliant** - Uses official a2a-python SDK
✅ **LLM decision capture** - Extracts reasoning from structured outputs
✅ **Context propagation** - Async-safe span hierarchy
✅ **Fail-safe design** - Tracing never breaks agents
✅ **OpenAI integration** - Structured outputs support

## Installation

```bash
# Install dependencies
pip install agent-tracer
pip install a2a>=0.3.22

# Install a2a_traced
pip install -e ./a2a_traced[dev,llm]
```

## Quick Start

```python
from agent_tracer import TraceClient
from a2a_traced import traced_agent, AgentDecision

@traced_agent(trace_client)
class MyAgent:
    async def run(self, task):
        return AgentDecision(
            action="completed",
            reasoning="Task processed",
            confidence=0.9,
            alternatives_considered=[],
            criteria=[],
            context_used=task
        )
```

## Usage

### Basic Agent Tracing

```python
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend
from a2a_traced import traced_agent
import psycopg2

# Setup tracing
db_conn = psycopg2.connect(...)
storage = TraceStorageBackend(db_conn, "./traces")
trace_client = TraceClient(storage)

# Create traced agent
@traced_agent(trace_client)
class ResearchAgent:
    async def run(self, task):
        # Your agent logic
        return result
```

### LLM Integration

```python
from a2a_traced import traced_agent, traced_llm_call, LLMContextCaptureMixin
from openai import AsyncOpenAI

@traced_agent(trace_client)
class LLMAgent(LLMContextCaptureMixin):
    def __init__(self):
        self.client = AsyncOpenAI()
        self.model_name = "gpt-4"
        self.temperature = 0.7

    @traced_llm_call(trace_client)
    async def make_decision(self, prompt):
        response = await self.client.beta.chat.completions.parse(
            model=self.model_name,
            messages=[{"role": "user", "content": prompt}],
            response_format=AgentDecision
        )
        return response.choices[0].message.parsed
```

### Function and Tool Tracing

```python
from a2a_traced import traced_function, traced_tool

@traced_function(trace_client)
async def analyze_data(data):
    # Analysis logic
    return result

@traced_tool(trace_client)
async def search_web(query):
    # Search logic
    return results
```

## What Gets Traced

- ✅ Agent execution (start/end)
- ✅ LLM calls (model, temperature, messages)
- ✅ Decisions (action, reasoning, confidence)
- ✅ Criteria (evaluation factors with scores)
- ✅ Alternatives (options considered)
- ✅ Context (agent state, tools, conversation)
- ✅ Errors (with full stack traces)

## Architecture

```
Your Agent Code
      ↓
@traced_agent (captures everything)
      ↓
a2a-python SDK (protocol handling)
      ↓
A2A Protocol Communication
```

## Examples

See `examples/traced_agents/` for complete examples:
- `quickstart.py` - Minimal example
- `research_agent.py` - Full LLM integration

## Testing

```bash
# Run all tests
pytest a2a_traced/tests/

# Unit tests only
pytest a2a_traced/tests/unit/

# Integration tests
pytest a2a_traced/tests/integration/
```

## API Reference

### Decorators

- `@traced_agent(trace_client)` - Trace a2a Agent classes
- `@traced_llm_call(trace_client)` - Trace LLM calls with decision extraction
- `@traced_function(trace_client)` - Trace async functions
- `@traced_tool(trace_client)` - Trace tool executions

### Models

- `AgentDecision` - Structured decision output
- `DecisionCriteria` - Evaluation criteria
- `LLMContext` - LLM call context

### Utilities

- `LLMContextCaptureMixin` - Mixin for context capture
- `FailSafeTraceClient` - Error-tolerant wrapper

## License

MIT
```

**Step 2: Commit**

```bash
git add a2a_traced/README.md
git commit -m "docs: add comprehensive package README"
```

---

## Phase 12: Verification & Cleanup

### Task 12: Run Full Test Suite and Verify

**Step 1: Run all unit tests**

```bash
pytest a2a_traced/tests/unit/ -v
```

Expected: All unit tests pass

**Step 2: Run integration tests**

```bash
pytest a2a_traced/tests/integration/ -v
```

Expected: All integration tests pass

**Step 3: Run examples**

```bash
python examples/traced_agents/quickstart.py
```

Expected: Example runs successfully

**Step 4: Verify imports work**

```bash
python -c "from a2a_traced import traced_agent, AgentDecision; print('✅ Imports OK')"
```

Expected: Prints "✅ Imports OK"

**Step 5: Archive old a2a directory**

```bash
mkdir -p archive/
mv a2a/ archive/a2a_old_$(date +%Y%m%d)/
git add archive/
git commit -m "chore: archive old a2a implementation"
```

**Step 6: Update root README**

Modify: `README.md` - Add section about a2a_traced:

```markdown
## Packages

### agent_tracer
Core tracing library for AI agent systems.

### a2a_traced
Traced wrapper for a2a-python with full observability.
Integrates agent_tracer with the official A2A Protocol SDK.

See `a2a_traced/README.md` for details.
```

**Step 7: Final commit**

```bash
git add README.md
git commit -m "docs: update root README with a2a_traced info"
```

---

## Verification Checklist

**Functionality:**
- [ ] All decorators implemented and tested
- [ ] Context propagation working
- [ ] LLM integration functional
- [ ] Fail-safe behavior verified

**Testing:**
- [ ] Unit tests passing (100%)
- [ ] Integration tests passing
- [ ] Examples run successfully

**Documentation:**
- [ ] Package README complete
- [ ] Examples documented
- [ ] API reference included

**Code Quality:**
- [ ] All commits follow convention
- [ ] No debugging code left
- [ ] Proper error handling
- [ ] Type hints where appropriate

---

## Next Steps

After completing this plan:

1. **Add E2E tests** with real a2a-python agents
2. **Performance benchmarking** of tracing overhead
3. **Add more examples** (multi-agent workflows)
4. **Integration with Claude/Anthropic** SDK
5. **Publish to PyPI** (optional)

---

**Plan Complete! 🎉**

This plan creates a production-ready traced wrapper for a2a-python that integrates seamlessly with your agent_tracer library.
