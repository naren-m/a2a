"""
Coordinator Pattern Example - Task delegation and coordination.

This example demonstrates:
- Coordinator agent breaking down complex tasks
- Task delegation to specialized worker agents
- Result aggregation and coordination
- Full workflow orchestration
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
)
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend


def main():
    """Run coordinator pattern demo."""
    print("=" * 70)
    print("  Coordinator Pattern Demo")
    print("=" * 70)
    print()
    print("This demo shows how a coordinator agent orchestrates multiple")
    print("specialized agents to complete a complex task.")
    print()

    # Setup
    storage_dir = tempfile.mkdtemp(prefix="coordinator_demo_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    # Start trace
    trace_id = trace_client.start_trace(
        trigger_type="coordinator_demo",
        triggered_by="user",
        metadata={"demo": "coordinator_pattern"}
    )

    # Create coordinator and worker agents
    print("→ Creating agent team...")
    coordinator = CoordinatorAgent("coordinator", "Project Manager", trace_client, registry)
    research = ResearchAgent("research", "Research Specialist", trace_client, registry)
    analysis = AnalysisAgent("analysis", "Data Analyst", trace_client, registry)
    synthesis = SynthesisAgent("synthesis", "Report Writer", trace_client, registry)

    # Register all agents
    registry.register(coordinator)
    registry.register(research)
    registry.register(analysis)
    registry.register(synthesis)

    print(f"✓ Team assembled: {len(registry.agents)} agents")
    for agent_id in registry.agents.keys():
        print(f"  - {agent_id}")
    print()

    # Define complex task
    task = {
        "topic": "Multi-Agent Systems in Production",
        "complexity": "high",
        "requirements": [
            "Research current state-of-the-art",
            "Analyze implementation patterns",
            "Synthesize best practices"
        ]
    }

    print("→ Complex task received by coordinator:")
    print(f"  Topic: {task['topic']}")
    print(f"  Complexity: {task['complexity']}")
    print(f"  Requirements: {len(task['requirements'])} items")
    print()

    # Coordinator processes task (delegates to workers)
    print("→ Coordinator delegating to worker agents...")
    print()
    result = coordinator.process(task)

    # Show results
    print()
    print("=" * 70)
    print("  Workflow Results")
    print("=" * 70)
    print(f"Status: {result['status']}")
    print(f"Coordinator: {result['coordinator']}")
    print(f"Subtasks completed: {result['subtasks_completed']}")
    print()
    print("Individual Results:")
    for agent_id, agent_result in result['results'].items():
        print(f"\n  {agent_id}:")
        print(f"    Status: {agent_result.get('status', 'N/A')}")
        if 'confidence' in agent_result:
            print(f"    Confidence: {agent_result['confidence']}")
        if 'quality_score' in agent_result:
            print(f"    Quality Score: {agent_result['quality_score']}")
    print()

    # Show communication pattern
    stats = registry.get_stats()
    print("=" * 70)
    print("  Communication Pattern")
    print("=" * 70)
    print(f"Total messages exchanged: {stats['total_messages']}")
    print()
    print("Message flow by agent:")
    for agent_id, agent_stats in stats['agents'].items():
        sent = agent_stats['messages_sent']
        received = agent_stats['messages_received']
        print(f"  {agent_id:12} → sent: {sent:2} | received: {received:2}")
    print()

    # Complete trace
    trace_client.complete_trace(
        status="completed",
        summary={
            "demo": "coordinator_pattern",
            "task_complexity": task['complexity'],
            "agents_involved": len(registry.agents),
            "messages_exchanged": stats['total_messages'],
            "final_status": result['status']
        }
    )

    print(f"✓ Full trace saved to: {storage_dir}")
    print(f"  Trace ID: {trace_id}")
    print()


if __name__ == "__main__":
    main()
