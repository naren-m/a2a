"""
Integration tests for complete A2A workflows.
"""

import tempfile
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from a2a_system import (
    CoordinatorAgent,
    ResearchAgent,
    AnalysisAgent,
    SynthesisAgent,
    AgentRegistry,
    MessageType,
)
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend


def test_full_workflow():
    """Test complete A2A workflow with all agents."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    # Start trace
    trace_id = trace_client.start_trace(
        trigger_type="integration_test",
        triggered_by="pytest",
        metadata={"test": "full_workflow"}
    )

    # Create all agents
    coordinator = CoordinatorAgent("coord", "Coordinator", trace_client, registry)
    research = ResearchAgent("research_agent", "Researcher", trace_client, registry)
    analysis = AnalysisAgent("analysis_agent", "Analyzer", trace_client, registry)
    synthesis = SynthesisAgent("synthesis_agent", "Synthesizer", trace_client, registry)

    registry.register(coordinator)
    registry.register(research)
    registry.register(analysis)
    registry.register(synthesis)

    # Execute workflow
    task = {"topic": "Integration Test Topic", "complexity": "high"}
    result = coordinator.process(task)

    # Complete trace
    trace_client.complete_trace(
        status="completed",
        summary={"test": "full_workflow", "result": result["status"]}
    )

    # Verify results
    assert result["status"] == "completed"
    assert result["subtasks_completed"] == 3
    assert "research" in result["results"]
    assert "analysis" in result["results"]
    assert "synthesis" in result["results"]

    # Verify message flow
    stats = registry.get_stats()
    assert stats["total_agents"] == 4
    assert stats["total_messages"] >= 6  # At least 3 requests + 3 responses

    # Verify trace was stored
    stored_trace = storage.get_trace_full(trace_id)
    assert stored_trace is not None
    assert stored_trace["status"] == "completed"


def test_multi_agent_communication():
    """Test communication patterns between multiple agents."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "pytest", {})

    # Create agents
    research = ResearchAgent("research_agent", "Researcher", trace_client, registry)
    analysis = AnalysisAgent("analysis_agent", "Analyzer", trace_client, registry)

    registry.register(research)
    registry.register(analysis)

    # Research agent processes task and sends help request manually
    result = research.process({"topic": "Test", "depth": "basic"})

    # Send explicit help request to analysis agent
    research.send_message("analysis_agent", MessageType.HELP_REQUEST, {"help_type": "validation"})

    # Verify communication happened
    assert result["status"] == "completed"
    assert research.message_count > 0  # Sent help request
    assert len(analysis.inbox) > 0  # Received help request


def test_error_handling():
    """Test error handling in A2A system."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "pytest", {})

    sender = ResearchAgent("sender", "Sender", trace_client, registry)
    registry.register(sender)

    # Try to send message to non-existent agent
    from a2a_system import MessageType
    message = sender.send_message(
        recipient="nonexistent",
        msg_type=MessageType.TASK_REQUEST,
        content={"task": "test"}
    )

    # Should not crash, message is sent but not delivered
    assert message is not None
    assert message.recipient == "nonexistent"


def test_trace_completeness():
    """Test that all A2A interactions are properly traced."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_id = trace_client.start_trace("test", "pytest", {})

    coordinator = CoordinatorAgent("coord", "Coordinator", trace_client, registry)
    research = ResearchAgent("research_agent", "Researcher", trace_client, registry)
    analysis = AnalysisAgent("analysis_agent", "Analyzer", trace_client, registry)
    synthesis = SynthesisAgent("synthesis_agent", "Synthesizer", trace_client, registry)

    registry.register(coordinator)
    registry.register(research)
    registry.register(analysis)
    registry.register(synthesis)

    # Execute workflow
    coordinator.process({"topic": "Trace Test"})

    # Complete trace
    trace_client.complete_trace("completed", {})

    # Verify trace structure
    trace = storage.get_trace_full(trace_id)
    assert trace is not None
    assert len(trace["spans"]) > 0

    # Verify spans contain communication steps
    has_send = False
    has_receive = False

    for span in trace["spans"]:
        if "Send Message" in span.get("name", ""):
            has_send = True
        if "Receive Message" in span.get("name", ""):
            has_receive = True

    assert has_send, "Trace should contain message send spans"
    assert has_receive, "Trace should contain message receive spans"


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
