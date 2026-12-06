"""
Simple A2A Demo - Two agents communicating directly.

This example demonstrates the basics of Agent-to-Agent communication:
- Two agents sending messages to each other
- Direct message passing without coordination
- Basic task execution and response handling
"""

import tempfile
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from a2a_system import (
    ResearchAgent,
    AnalysisAgent,
    AgentRegistry,
    MessageType,
)
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend


def main():
    """Run simple 2-agent communication demo."""
    print("=" * 60)
    print("  Simple A2A Communication Demo")
    print("=" * 60)
    print()

    # Setup
    storage_dir = tempfile.mkdtemp(prefix="simple_a2a_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    # Start trace
    trace_id = trace_client.start_trace(
        trigger_type="simple_demo",
        triggered_by="user",
        metadata={"demo": "simple_a2a"}
    )

    # Create two agents
    print("→ Creating Research and Analysis agents...")
    research = ResearchAgent("alice", "Alice (Researcher)", trace_client, registry)
    analysis = AnalysisAgent("bob", "Bob (Analyzer)", trace_client, registry)

    registry.register(research)
    registry.register(analysis)
    print(f"✓ Agents registered: {list(registry.agents.keys())}")
    print()

    # Alice does research and sends results to Bob
    print("→ Alice researching topic...")
    research_result = research.process({
        "topic": "Agent Communication Patterns",
        "depth": "basic"
    })
    print(f"✓ Research complete (confidence: {research_result['confidence']})")
    print()

    # Alice asks Bob for help analyzing
    print("→ Alice requesting Bob's analysis...")
    help_msg = research.send_message(
        recipient="bob",
        msg_type=MessageType.HELP_REQUEST,
        content={
            "help_type": "analysis",
            "data": research_result
        }
    )
    print(f"✓ Message sent: {help_msg.message_id}")
    print()

    # Bob processes the help request
    print("→ Bob analyzing research data...")
    analysis_result = analysis.process({
        "research_data": research_result
    })
    print(f"✓ Analysis complete (confidence: {analysis_result['confidence']})")
    print()

    # Bob sends response back to Alice
    print("→ Bob sending results back to Alice...")
    response_msg = analysis.send_message(
        recipient="alice",
        msg_type=MessageType.HELP_RESPONSE,
        content={
            "analysis": analysis_result,
            "original_request": help_msg.message_id
        }
    )
    print(f"✓ Response sent: {response_msg.message_id}")
    print()

    # Show communication stats
    stats = registry.get_stats()
    print("=" * 60)
    print("  Communication Summary")
    print("=" * 60)
    print(f"Total agents:   {stats['total_agents']}")
    print(f"Total messages: {stats['total_messages']}")
    print()
    for agent_id, agent_stats in stats['agents'].items():
        print(f"  {agent_id}:")
        print(f"    Messages sent:     {agent_stats['messages_sent']}")
        print(f"    Messages received: {agent_stats['messages_received']}")
    print()

    # Complete trace
    trace_client.complete_trace(
        status="completed",
        summary={
            "demo": "simple_a2a",
            "agents": 2,
            "messages": stats['total_messages']
        }
    )

    print(f"✓ Trace saved to: {storage_dir}")
    print(f"  Trace ID: {trace_id}")
    print()


if __name__ == "__main__":
    main()
