"""
Unit tests for A2A message system.
"""

import tempfile
import sys
import os
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from a2a_system import Message, MessageType, AgentRegistry, ResearchAgent
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend


def test_message_creation():
    """Test message object creation."""
    msg = Message(
        sender="agent1",
        recipient="agent2",
        msg_type=MessageType.TASK_REQUEST,
        content={"task": "test"},
        timestamp=datetime.utcnow().isoformat(),
        message_id="msg_123"
    )

    assert msg.sender == "agent1"
    assert msg.recipient == "agent2"
    assert msg.msg_type == MessageType.TASK_REQUEST
    assert msg.content["task"] == "test"
    assert msg.message_id == "msg_123"


def test_message_types():
    """Test all message types."""
    types = [
        MessageType.TASK_REQUEST,
        MessageType.TASK_RESPONSE,
        MessageType.HELP_REQUEST,
        MessageType.HELP_RESPONSE,
        MessageType.STATUS_UPDATE,
        MessageType.ERROR
    ]

    for msg_type in types:
        assert isinstance(msg_type, MessageType)
        assert msg_type.value is not None


def test_message_delivery():
    """Test message delivery through registry."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "unit_test", {})

    sender = ResearchAgent("sender", "Sender", trace_client, registry)
    receiver = ResearchAgent("receiver", "Receiver", trace_client, registry)

    registry.register(sender)
    registry.register(receiver)

    # Create and deliver message manually
    msg = Message(
        sender="sender",
        recipient="receiver",
        msg_type=MessageType.STATUS_UPDATE,
        content={"status": "working"},
        timestamp=datetime.utcnow().isoformat(),
        message_id="msg_test"
    )

    registry.deliver_message(msg)

    assert len(receiver.inbox) == 1
    assert receiver.inbox[0].message_id == "msg_test"
    assert len(registry.message_log) == 1


def test_message_log():
    """Test message logging in registry."""
    storage_dir = tempfile.mkdtemp(prefix="test_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    trace_client.start_trace("test", "unit_test", {})

    agent1 = ResearchAgent("agent1", "Agent1", trace_client, registry)
    agent2 = ResearchAgent("agent2", "Agent2", trace_client, registry)

    registry.register(agent1)
    registry.register(agent2)

    # Send multiple messages
    agent1.send_message("agent2", MessageType.STATUS_UPDATE, {"status": "starting"})
    agent2.send_message("agent1", MessageType.STATUS_UPDATE, {"status": "ready"})
    agent1.send_message("agent2", MessageType.STATUS_UPDATE, {"status": "ok"})

    # Verify only the messages we explicitly sent (not auto-responses)
    assert len(registry.message_log) == 3
    assert registry.message_log[0].msg_type == MessageType.STATUS_UPDATE
    assert registry.message_log[1].msg_type == MessageType.STATUS_UPDATE
    assert registry.message_log[2].msg_type == MessageType.STATUS_UPDATE


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
