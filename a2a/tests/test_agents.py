"""
Unit tests for A2A agents.
"""

import tempfile
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from a2a_system import (
    BaseAgent,
    CoordinatorAgent,
    ResearchAgent,
    AnalysisAgent,
    SynthesisAgent,
    AgentRegistry,
    MessageType,
)
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend


def test_agent_creation():
    """Test basic agent creation."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    agent = CoordinatorAgent("test_coord", "Test Coordinator", trace_client, registry)

    assert agent.agent_id == "test_coord"
    assert agent.role == "Test Coordinator"
    assert agent.message_count == 0
    assert len(agent.inbox) == 0


def test_agent_registration():
    """Test agent registration in registry."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    agent1 = ResearchAgent("research1", "Researcher", trace_client, registry)
    agent2 = AnalysisAgent("analysis1", "Analyzer", trace_client, registry)

    registry.register(agent1)
    registry.register(agent2)

    assert len(registry.agents) == 2
    assert "research1" in registry.agents
    assert "analysis1" in registry.agents


def test_message_sending():
    """Test message sending between agents."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "unit_test", {})

    sender = ResearchAgent("sender", "Sender", trace_client, registry)
    receiver = AnalysisAgent("receiver", "Receiver", trace_client, registry)

    registry.register(sender)
    registry.register(receiver)

    # Send message
    message = sender.send_message(
        recipient="receiver",
        msg_type=MessageType.HELP_REQUEST,
        content={"help_type": "validation"}
    )

    assert message.sender == "sender"
    assert message.recipient == "receiver"
    assert message.msg_type == MessageType.HELP_REQUEST
    assert sender.message_count == 1
    assert len(receiver.inbox) == 1


def test_coordinator_process():
    """Test coordinator task processing."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "unit_test", {})

    # Create all agents
    coordinator = CoordinatorAgent("coord", "Coordinator", trace_client, registry)
    research = ResearchAgent("research", "Researcher", trace_client, registry)
    analysis = AnalysisAgent("analysis", "Analyzer", trace_client, registry)
    synthesis = SynthesisAgent("synthesis", "Synthesizer", trace_client, registry)

    registry.register(coordinator)
    registry.register(research)
    registry.register(analysis)
    registry.register(synthesis)

    # Process task
    result = coordinator.process({"topic": "Test Topic"})

    assert result["status"] == "completed"
    assert result["coordinator"] == "coord"
    assert result["subtasks_completed"] == 3
    assert "results" in result


def test_research_agent_process():
    """Test research agent processing."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "unit_test", {})

    research = ResearchAgent("research", "Researcher", trace_client, registry)
    registry.register(research)

    result = research.process({"topic": "Test", "depth": "basic"})

    assert result["status"] == "completed"
    assert result["topic"] == "Test"
    assert "confidence" in result
    assert result["confidence"] > 0


def test_analysis_agent_process():
    """Test analysis agent processing."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "unit_test", {})

    analysis = AnalysisAgent("analysis", "Analyzer", trace_client, registry)
    registry.register(analysis)

    result = analysis.process({"research_data": {"sources": 10}})

    assert result["status"] == "completed"
    assert "patterns" in result
    assert "confidence" in result


def test_synthesis_agent_process():
    """Test synthesis agent processing."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "unit_test", {})

    synthesis = SynthesisAgent("synthesis", "Synthesizer", trace_client, registry)
    registry.register(synthesis)

    result = synthesis.process({
        "research": {"confidence": 0.8},
        "analysis": {"confidence": 0.9}
    })

    assert result["status"] == "completed"
    assert "summary" in result
    assert "quality_score" in result


def test_registry_stats():
    """Test registry statistics."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "unit_test", {})

    agent1 = ResearchAgent("research", "Researcher", trace_client, registry)
    agent2 = AnalysisAgent("analysis", "Analyzer", trace_client, registry)

    registry.register(agent1)
    registry.register(agent2)

    # Send a message
    agent1.send_message("analysis", MessageType.HELP_REQUEST, {"help": "test"})

    stats = registry.get_stats()

    assert stats["total_agents"] == 2
    assert stats["total_messages"] == 1
    assert "research" in stats["agents"]
    assert "analysis" in stats["agents"]


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
