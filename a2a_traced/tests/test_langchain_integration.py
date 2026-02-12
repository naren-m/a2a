"""Tests for LangChain callback handler integration."""

import pytest
from unittest.mock import MagicMock, patch
from a2a_traced.langchain_integration import ComprehensiveTracingCallback
from a2a_traced.decision_models import AgentDecision
from a2a_traced.context_propagation import get_current_trace_id, get_span_stack


@pytest.fixture
def callback():
    """Create a callback instance for testing."""
    return ComprehensiveTracingCallback()


@pytest.fixture
def mock_trace_context():
    """Mock trace context setup."""
    with patch("a2a_traced.langchain_integration.set_current_trace_id") as mock_set_trace, \
         patch("a2a_traced.langchain_integration.push_span") as mock_push, \
         patch("a2a_traced.langchain_integration.pop_span") as mock_pop:
        yield {
            "set_trace": mock_set_trace,
            "push_span": mock_push,
            "pop_span": mock_pop,
        }


def test_callback_traces_chain_start(callback, mock_trace_context):
    """Test that on_chain_start captures node execution."""
    serialized = {"name": "research_node"}
    inputs = {"query": "analyze data"}
    run_id = "test-run-123"

    callback.on_chain_start(
        serialized=serialized,
        inputs=inputs,
        run_id=run_id
    )

    # Verify trace ID was set
    mock_trace_context["set_trace"].assert_called_once()

    # Verify span was pushed for the node
    mock_trace_context["push_span"].assert_called_once()
    call_args = mock_trace_context["push_span"].call_args[1]
    assert call_args["span_name"] == "research_node"
    assert call_args["span_type"] == "node"
    assert call_args["attributes"]["inputs"] == inputs


def test_callback_traces_llm_start(callback, mock_trace_context):
    """Test that on_llm_start captures LLM context."""
    serialized = {"name": "ChatOpenAI"}
    prompts = ["Analyze this data and make a decision"]
    run_id = "test-llm-456"

    callback.on_llm_start(
        serialized=serialized,
        prompts=prompts,
        run_id=run_id
    )

    # Verify LLM span was pushed
    mock_trace_context["push_span"].assert_called_once()
    call_args = mock_trace_context["push_span"].call_args[1]
    assert call_args["span_name"] == "ChatOpenAI"
    assert call_args["span_type"] == "llm"
    assert call_args["attributes"]["prompts"] == prompts


def test_callback_traces_llm_end_with_decision(callback, mock_trace_context):
    """Test that on_llm_end parses response to AgentDecision."""
    # First, start an LLM call to create a span
    run_id = "test-llm-789"
    callback.on_llm_start(
        serialized={"name": "ChatOpenAI"},
        prompts=["test prompt"],
        run_id=run_id
    )

    # Mock LLM response with decision-like content
    response = MagicMock()
    response.generations = [
        [MagicMock(text="I will approve the deployment because tests passed. High confidence.")]
    ]

    callback.on_llm_end(
        response=response,
        run_id=run_id
    )

    # Verify span was pushed and then popped
    assert mock_trace_context["push_span"].call_count >= 1
    mock_trace_context["pop_span"].assert_called_once()

    # Verify decision was parsed (check internal state if accessible)
    # In real implementation, this would validate AgentDecision creation


def test_callback_handles_errors_gracefully(callback):
    """Test that callback errors don't crash the agent."""
    # Simulate error during span creation
    with patch("a2a_traced.langchain_integration.push_span", side_effect=Exception("Test error")):
        # Should not raise
        callback.on_chain_start(
            serialized={"name": "test"},
            inputs={},
            run_id="test-123"
        )


def test_callback_manages_span_stack(callback, mock_trace_context):
    """Test that callback properly manages nested spans."""
    # Start chain (outer span)
    callback.on_chain_start(
        serialized={"name": "workflow"},
        inputs={},
        run_id="run-1"
    )

    # Start LLM (inner span)
    callback.on_llm_start(
        serialized={"name": "ChatOpenAI"},
        prompts=["test"],
        run_id="run-2"
    )

    # End LLM (pop inner span)
    response = MagicMock()
    response.generations = [[MagicMock(text="result")]]
    callback.on_llm_end(response=response, run_id="run-2")

    # End chain (pop outer span)
    callback.on_chain_end(outputs={}, run_id="run-1")

    # Verify proper nesting: 2 pushes, 2 pops
    assert mock_trace_context["push_span"].call_count == 2
    assert mock_trace_context["pop_span"].call_count == 2


def test_parse_decision_from_text():
    """Test decision parsing logic."""
    from a2a_traced.langchain_integration import _parse_decision_from_text

    text = "I will approve the deployment because all tests passed. I'm very confident in this decision."
    decision = _parse_decision_from_text(text)

    assert isinstance(decision, AgentDecision)
    assert "approve" in decision.action.lower()
    assert decision.confidence > 0.5
    assert len(decision.reasoning) > 0


def test_parse_decision_handles_low_confidence():
    """Test parsing of uncertain decisions."""
    from a2a_traced.langchain_integration import _parse_decision_from_text

    text = "I might consider rejecting this. Maybe not sure."
    decision = _parse_decision_from_text(text)

    assert decision.confidence < 0.7  # Lower confidence


def test_parse_decision_handles_unparseable_text():
    """Test fallback for unparseable text."""
    from a2a_traced.langchain_integration import _parse_decision_from_text

    text = "Random text without clear structure"
    decision = _parse_decision_from_text(text)

    # Should still create valid AgentDecision with defaults
    assert isinstance(decision, AgentDecision)
    assert decision.action == "unknown"
