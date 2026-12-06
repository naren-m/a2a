"""Test traced_workflow context manager for unified multi-agent tracing."""

import asyncio
import pytest
from unittest.mock import MagicMock, patch

from a2a_traced.workflow import traced_workflow
from a2a_traced.context_propagation import (
    get_current_trace_id,
    clear_trace_context,
)


@pytest.fixture
def mock_trace_client():
    """Create a mock TraceClient for testing."""
    client = MagicMock()
    client.start_trace.return_value = "test-trace-123"
    return client


@pytest.fixture(autouse=True)
def clear_context():
    """Clear trace context before and after each test."""
    clear_trace_context()
    yield
    clear_trace_context()


def test_traced_workflow_creates_trace_and_sets_context(mock_trace_client):
    """Test traced_workflow creates trace and sets context correctly."""
    async def workflow():
        async with traced_workflow(
            mock_trace_client,
            workflow_name="Test Workflow",
            metadata={"test": "data"}
        ) as trace_id:
            # Verify trace was started
            assert trace_id == "test-trace-123"

            # Verify context was set
            assert get_current_trace_id() == "test-trace-123"

            return "success"

    result = asyncio.run(workflow())

    # Verify trace was started with correct parameters
    mock_trace_client.start_trace.assert_called_once_with(
        trigger_type="multi_agent_workflow",
        triggered_by="Test Workflow",
        metadata={
            "workflow_name": "Test Workflow",
            "test": "data"
        }
    )

    # Verify trace was completed successfully
    mock_trace_client.complete_trace.assert_called_once()
    call_args = mock_trace_client.complete_trace.call_args
    assert call_args[1]["status"] == "completed"
    assert "workflow_name" in call_args[1]["summary"]

    # Verify context was cleaned up
    assert get_current_trace_id() is None
    assert result == "success"


def test_traced_workflow_cleans_up_context_on_success(mock_trace_client):
    """Test traced_workflow clears context after successful completion."""
    async def workflow():
        async with traced_workflow(
            mock_trace_client,
            workflow_name="Test Workflow"
        ) as trace_id:
            # Context should be set during workflow
            assert get_current_trace_id() == trace_id
            return "done"

    asyncio.run(workflow())

    # Context should be cleared after workflow
    assert get_current_trace_id() is None


def test_traced_workflow_handles_errors_and_cleans_up(mock_trace_client):
    """Test traced_workflow handles errors and still cleans up context."""
    async def workflow():
        async with traced_workflow(
            mock_trace_client,
            workflow_name="Test Workflow"
        ) as trace_id:
            # Verify context is set
            assert get_current_trace_id() == trace_id

            # Simulate an error
            raise ValueError("Test error")

    # Error should propagate
    with pytest.raises(ValueError, match="Test error"):
        asyncio.run(workflow())

    # Verify trace was marked as failed
    mock_trace_client.complete_trace.assert_called_once()
    call_args = mock_trace_client.complete_trace.call_args
    assert call_args[1]["status"] == "failed"
    assert "error" in call_args[1]["summary"]
    assert call_args[1]["summary"]["error"] == "Test error"
    assert call_args[1]["summary"]["error_type"] == "ValueError"

    # Context should still be cleaned up
    assert get_current_trace_id() is None


def test_traced_workflow_uses_existing_trace_if_present(mock_trace_client):
    """Test traced_workflow reuses existing trace instead of creating new one."""
    async def nested_workflow():
        # Set up existing trace context
        from a2a_traced.context_propagation import set_current_trace_id
        set_current_trace_id("existing-trace-456")

        async with traced_workflow(
            mock_trace_client,
            workflow_name="Nested Workflow"
        ) as trace_id:
            # Should use existing trace
            assert trace_id == "existing-trace-456"
            return "nested"

    result = asyncio.run(nested_workflow())

    # Should NOT have called start_trace (using existing trace)
    mock_trace_client.start_trace.assert_not_called()

    # Should NOT have called complete_trace (not owner of trace)
    mock_trace_client.complete_trace.assert_not_called()

    assert result == "nested"


def test_traced_workflow_custom_trigger_type(mock_trace_client):
    """Test traced_workflow with custom trigger_type."""
    async def workflow():
        async with traced_workflow(
            mock_trace_client,
            workflow_name="Custom Workflow",
            trigger_type="custom_trigger"
        ):
            pass

    asyncio.run(workflow())

    # Verify custom trigger type was used
    mock_trace_client.start_trace.assert_called_once()
    call_args = mock_trace_client.start_trace.call_args
    assert call_args[1]["trigger_type"] == "custom_trigger"


def test_traced_workflow_no_metadata(mock_trace_client):
    """Test traced_workflow works without metadata."""
    async def workflow():
        async with traced_workflow(
            mock_trace_client,
            workflow_name="Simple Workflow"
        ):
            return "ok"

    result = asyncio.run(workflow())

    # Verify metadata contains only workflow_name
    mock_trace_client.start_trace.assert_called_once()
    call_args = mock_trace_client.start_trace.call_args
    assert call_args[1]["metadata"] == {"workflow_name": "Simple Workflow"}
    assert result == "ok"


def test_traced_workflow_preserves_return_value(mock_trace_client):
    """Test traced_workflow preserves values returned from workflow."""
    async def workflow():
        async with traced_workflow(
            mock_trace_client,
            workflow_name="Test Workflow"
        ):
            return {"result": "success", "count": 42}

    result = asyncio.run(workflow())
    assert result == {"result": "success", "count": 42}


def test_traced_workflow_context_isolation():
    """Test multiple concurrent workflows have isolated contexts."""
    client1 = MagicMock()
    client1.start_trace.return_value = "trace-A"

    client2 = MagicMock()
    client2.start_trace.return_value = "trace-B"

    async def workflow_a():
        async with traced_workflow(client1, workflow_name="Workflow A") as trace_id:
            await asyncio.sleep(0.01)
            assert get_current_trace_id() == "trace-A"
            return trace_id

    async def workflow_b():
        async with traced_workflow(client2, workflow_name="Workflow B") as trace_id:
            await asyncio.sleep(0.01)
            assert get_current_trace_id() == "trace-B"
            return trace_id

    async def run_concurrent():
        results = await asyncio.gather(workflow_a(), workflow_b())
        return results

    results = asyncio.run(run_concurrent())

    # Each workflow should have maintained its own trace ID
    assert results == ["trace-A", "trace-B"]

    # Context should be cleared after all workflows
    assert get_current_trace_id() is None


def test_traced_workflow_integration_with_agents():
    """Test traced_workflow works with traced agents."""
    from a2a_traced.decorators import traced_agent

    # Create mock agent class
    class TestAgent:
        async def run(self, task):
            # Verify we're in a workflow context
            assert get_current_trace_id() is not None
            return {"result": "agent completed"}

    client = MagicMock()
    client.start_trace.return_value = "workflow-trace"
    client.span = MagicMock()

    # Create mock span context manager
    span_mock = MagicMock()
    span_mock.__enter__ = MagicMock(return_value=span_mock)
    span_mock.__exit__ = MagicMock(return_value=None)
    client.span.return_value = span_mock

    # Apply traced_agent decorator
    TracedAgent = traced_agent(client)(TestAgent)

    async def workflow():
        async with traced_workflow(
            client,
            workflow_name="Agent Workflow"
        ):
            agent = TracedAgent()
            result = await agent.run({"task": "test"})
            return result

    result = asyncio.run(workflow())

    # Verify workflow completed
    assert result == {"result": "agent completed"}

    # Verify trace was started and completed
    client.start_trace.assert_called_once()
    client.complete_trace.assert_called_once()


def test_traced_workflow_summary_contains_workflow_info(mock_trace_client):
    """Test complete_trace summary contains workflow information."""
    async def workflow():
        async with traced_workflow(
            mock_trace_client,
            workflow_name="Test Workflow",
            metadata={
                "agents": ["agent1", "agent2"],
                "task": "Test task"
            }
        ):
            pass

    asyncio.run(workflow())

    # Verify summary contains workflow info
    call_args = mock_trace_client.complete_trace.call_args
    summary = call_args[1]["summary"]
    assert summary["workflow_name"] == "Test Workflow"
    assert "agents" in summary
    assert "task" in summary
