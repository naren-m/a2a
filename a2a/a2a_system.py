#!/usr/bin/env python3
"""
Agent-to-Agent (A2A) Communication System with Full Tracing

A multi-agent system where agents communicate, coordinate, and help each other
solve complex tasks. All interactions are traced using Agent Tracer.

Example: Research Task Decomposition
- Coordinator Agent: Breaks down tasks and delegates
- Research Agent: Gathers information
- Analysis Agent: Analyzes data and patterns
- Synthesis Agent: Combines results into final output
"""

import time
import tempfile
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from enum import Enum

try:
    from agent_tracer import TraceClient
    from agent_tracer.storage import TraceStorageBackend
except ImportError:
    print("❌ Agent Tracer not installed!")
    print("Run: pip install -e .")
    exit(1)


class MessageType(Enum):
    """Types of messages agents can send to each other."""
    TASK_REQUEST = "task_request"
    TASK_RESPONSE = "task_response"
    HELP_REQUEST = "help_request"
    HELP_RESPONSE = "help_response"
    STATUS_UPDATE = "status_update"
    ERROR = "error"


@dataclass
class Message:
    """A message sent between agents."""
    sender: str
    recipient: str
    msg_type: MessageType
    content: Dict[str, Any]
    timestamp: str
    message_id: str


class BaseAgent:
    """
    Base class for all agents in the A2A system.

    Each agent has:
    - Unique ID and role
    - Trace client for logging
    - Message inbox/outbox
    - Reference to agent registry
    """

    def __init__(self, agent_id: str, role: str, trace_client: TraceClient, registry: 'AgentRegistry'):
        self.agent_id = agent_id
        self.role = role
        self.trace_client = trace_client
        self.registry = registry
        self.inbox: List[Message] = []
        self.message_count = 0

    def send_message(self, recipient: str, msg_type: MessageType, content: Dict[str, Any]) -> Message:
        """Send a message to another agent."""
        import uuid
        from datetime import datetime

        message = Message(
            sender=self.agent_id,
            recipient=recipient,
            msg_type=msg_type,
            content=content,
            timestamp=datetime.utcnow().isoformat(),
            message_id=f"msg_{uuid.uuid4().hex[:8]}"
        )

        # Trace the message
        with self.trace_client.span(f"Send Message to {recipient}", "communication"):
            self.trace_client.add_step(
                name=f"Send {msg_type.value}",
                step_type="message_send",
                input_data={
                    "recipient": recipient,
                    "msg_type": msg_type.value,
                    "message_id": message.message_id
                },
                output_data={
                    "status": "sent",
                    "content_preview": str(content)[:100]
                }
            )

            # Store the full message as artifact
            self.trace_client.add_artifact(
                name=f"Message {message.message_id}",
                artifact_type="message",
                content={
                    "sender": message.sender,
                    "recipient": message.recipient,
                    "type": message.msg_type.value,
                    "content": message.content
                }
            )

        # Deliver the message
        self.registry.deliver_message(message)
        self.message_count += 1

        print(f"  📤 {self.agent_id} → {recipient}: {msg_type.value}")

        return message

    def receive_message(self, message: Message):
        """Receive a message from another agent."""
        self.inbox.append(message)

        # Trace message receipt
        with self.trace_client.span(f"Receive Message from {message.sender}", "communication"):
            self.trace_client.add_step(
                name=f"Receive {message.msg_type.value}",
                step_type="message_receive",
                input_data={
                    "sender": message.sender,
                    "msg_type": message.msg_type.value,
                    "message_id": message.message_id
                },
                output_data={
                    "status": "received",
                    "inbox_size": len(self.inbox)
                }
            )

        print(f"  📥 {self.agent_id} ← {message.sender}: {message.msg_type.value}")

    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Process a task. Override in subclasses."""
        raise NotImplementedError("Subclasses must implement process()")


class CoordinatorAgent(BaseAgent):
    """
    Coordinator Agent: Breaks down complex tasks and delegates to specialist agents.
    """

    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Break down task and coordinate specialist agents."""

        with self.trace_client.span("Coordinate Task", "coordination"):
            # Step 1: Analyze task
            print(f"\n🎯 {self.agent_id}: Analyzing task...")
            time.sleep(0.3)

            self.trace_client.add_step(
                name="Analyze Task Complexity",
                step_type="analysis",
                input_data={"task": task},
                output_data={"complexity": "high", "subtasks": 3}
            )

            # Step 2: Create subtasks
            subtasks = [
                {"type": "research", "topic": task.get("topic"), "depth": "comprehensive"},
                {"type": "analysis", "data_type": "patterns", "focus": "insights"},
                {"type": "synthesis", "format": "summary", "audience": "technical"}
            ]

            # Step 3: Delegate to specialist agents
            results = {}

            # Request research
            print(f"  📋 Delegating research task...")
            self.send_message(
                recipient="research_agent",
                msg_type=MessageType.TASK_REQUEST,
                content=subtasks[0]
            )

            # Simulate waiting for response (in real system, would be async)
            time.sleep(0.2)
            research_result = self._wait_for_response("research_agent")
            results["research"] = research_result

            # Request analysis
            print(f"  📋 Delegating analysis task...")
            self.send_message(
                recipient="analysis_agent",
                msg_type=MessageType.TASK_REQUEST,
                content={**subtasks[1], "research_data": research_result}
            )

            time.sleep(0.2)
            analysis_result = self._wait_for_response("analysis_agent")
            results["analysis"] = analysis_result

            # Request synthesis
            print(f"  📋 Delegating synthesis task...")
            self.send_message(
                recipient="synthesis_agent",
                msg_type=MessageType.TASK_REQUEST,
                content={
                    **subtasks[2],
                    "research": research_result,
                    "analysis": analysis_result
                }
            )

            time.sleep(0.2)
            synthesis_result = self._wait_for_response("synthesis_agent")
            results["synthesis"] = synthesis_result

            # Step 4: Record coordination decision
            self.trace_client.add_decision(
                name="Task Decomposition Strategy",
                reasoning="Complex task requires research, analysis, and synthesis phases",
                criteria=[
                    {"factor": "task_complexity", "score": 0.9, "weight": 0.5},
                    {"factor": "specialist_availability", "score": 1.0, "weight": 0.3},
                    {"factor": "coordination_overhead", "score": 0.7, "weight": 0.2}
                ],
                final_score=0.87
            )

            print(f"  ✅ Coordination complete!")

            return {
                "status": "completed",
                "coordinator": self.agent_id,
                "subtasks_completed": 3,
                "results": results
            }

    def _wait_for_response(self, agent_id: str) -> Dict[str, Any]:
        """Wait for response from a specific agent."""
        # In real system, this would be async/event-driven
        # Here we simulate by checking inbox
        for msg in self.inbox:
            if msg.sender == agent_id and msg.msg_type == MessageType.TASK_RESPONSE:
                return msg.content
        return {"status": "no_response"}


class ResearchAgent(BaseAgent):
    """
    Research Agent: Gathers information and data.
    """

    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Conduct research on the given topic."""

        with self.trace_client.span("Research Task", "research"):
            print(f"\n🔍 {self.agent_id}: Researching...")
            time.sleep(0.4)

            topic = task.get("topic", "unknown")
            depth = task.get("depth", "basic")

            # Simulate research
            self.trace_client.add_step(
                name="Gather Information",
                step_type="research",
                input_data={"topic": topic, "depth": depth},
                output_data={
                    "sources_found": 12,
                    "relevant_papers": 5,
                    "data_points": 150
                }
            )

            # Check if help is needed
            if depth == "comprehensive":
                print(f"  🤝 Requesting help from analysis agent...")
                self.send_message(
                    recipient="analysis_agent",
                    msg_type=MessageType.HELP_REQUEST,
                    content={"help_type": "data_validation", "samples": 10}
                )

            result = {
                "status": "completed",
                "topic": topic,
                "findings": f"Comprehensive research on {topic}",
                "sources": 12,
                "confidence": 0.85
            }

            # Store research artifact
            self.trace_client.add_artifact(
                name="Research Findings",
                artifact_type="research_data",
                content=result
            )

            print(f"  ✅ Research complete!")

            return result


class AnalysisAgent(BaseAgent):
    """
    Analysis Agent: Analyzes data and identifies patterns.
    """

    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze the provided data."""

        with self.trace_client.span("Analysis Task", "analysis"):
            print(f"\n📊 {self.agent_id}: Analyzing...")
            time.sleep(0.3)

            research_data = task.get("research_data", {})

            # Simulate analysis
            self.trace_client.add_step(
                name="Pattern Recognition",
                step_type="analysis",
                input_data={"data_size": len(str(research_data))},
                output_data={
                    "patterns_found": 8,
                    "anomalies": 2,
                    "confidence": 0.92
                }
            )

            # Decision point
            self.trace_client.add_decision(
                name="Analysis Approach",
                reasoning="Statistical analysis with pattern matching for high-confidence insights",
                criteria=[
                    {"factor": "data_quality", "score": 0.85, "weight": 0.4},
                    {"factor": "pattern_clarity", "score": 0.92, "weight": 0.6}
                ],
                final_score=0.89
            )

            result = {
                "status": "completed",
                "patterns": 8,
                "key_insights": [
                    "Trend identified in research data",
                    "Strong correlation detected",
                    "Anomaly requires attention"
                ],
                "confidence": 0.92
            }

            print(f"  ✅ Analysis complete!")

            return result


class SynthesisAgent(BaseAgent):
    """
    Synthesis Agent: Combines results into final output.
    """

    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Synthesize all results into final output."""

        with self.trace_client.span("Synthesis Task", "synthesis"):
            print(f"\n🧩 {self.agent_id}: Synthesizing...")
            time.sleep(0.3)

            research = task.get("research", {})
            analysis = task.get("analysis", {})

            # Simulate synthesis
            self.trace_client.add_step(
                name="Combine Results",
                step_type="synthesis",
                input_data={
                    "research_confidence": research.get("confidence", 0),
                    "analysis_confidence": analysis.get("confidence", 0)
                },
                output_data={
                    "synthesis_quality": 0.88,
                    "sections": 4,
                    "word_count": 500
                }
            )

            result = {
                "status": "completed",
                "summary": f"Synthesized findings from research and analysis",
                "quality_score": 0.88,
                "sections": ["Introduction", "Findings", "Analysis", "Conclusion"],
                "recommendations": [
                    "Continue monitoring trends",
                    "Address identified anomalies",
                    "Expand research scope"
                ]
            }

            # Store final artifact
            self.trace_client.add_artifact(
                name="Final Synthesis",
                artifact_type="synthesis_output",
                content=result
            )

            print(f"  ✅ Synthesis complete!")

            return result


class AgentRegistry:
    """
    Registry that manages all agents and routes messages between them.
    """

    def __init__(self):
        self.agents: Dict[str, BaseAgent] = {}
        self.message_log: List[Message] = []

    def register(self, agent: BaseAgent):
        """Register an agent."""
        self.agents[agent.agent_id] = agent
        print(f"  ✓ Registered: {agent.agent_id} ({agent.role})")

    def deliver_message(self, message: Message):
        """Deliver a message to the recipient agent."""
        self.message_log.append(message)

        recipient = self.agents.get(message.recipient)
        if recipient:
            recipient.receive_message(message)

            # If it's a task request, process it and send response
            if message.msg_type == MessageType.TASK_REQUEST:
                result = recipient.process(message.content)
                recipient.send_message(
                    recipient=message.sender,
                    msg_type=MessageType.TASK_RESPONSE,
                    content=result
                )
        else:
            print(f"  ❌ Agent not found: {message.recipient}")

    def get_stats(self) -> Dict[str, Any]:
        """Get statistics about the A2A system."""
        return {
            "total_agents": len(self.agents),
            "total_messages": len(self.message_log),
            "agents": {
                agent_id: {
                    "role": agent.role,
                    "messages_sent": agent.message_count,
                    "messages_received": len(agent.inbox)
                }
                for agent_id, agent in self.agents.items()
            }
        }


def main():
    """Run the A2A system demonstration."""

    print("=" * 70)
    print("  🤖 Agent-to-Agent (A2A) Communication System")
    print("=" * 70)
    print()

    # Setup storage and tracing
    print("📦 Setting up tracing infrastructure...")
    storage_dir = tempfile.mkdtemp(prefix="a2a_traces_")
    storage = TraceStorageBackend(None, storage_dir)
    print(f"  ✓ Storage: {storage_dir}")
    print()

    # Create agent registry
    print("🔧 Initializing agent registry...")
    registry = AgentRegistry()
    print()

    # Start main trace
    trace_client = TraceClient(storage)
    trace_id = trace_client.start_trace(
        trigger_type="a2a_demo",
        triggered_by="user",
        metadata={
            "system": "agent-to-agent",
            "version": "1.0",
            "scenario": "research_task_decomposition"
        }
    )

    print(f"📊 Trace ID: {trace_id}")
    print()

    # Create agents (each gets its own span in the main trace)
    print("🤖 Creating agents...")

    coordinator = CoordinatorAgent("coordinator", "Task Coordinator", trace_client, registry)
    research = ResearchAgent("research_agent", "Research Specialist", trace_client, registry)
    analysis = AnalysisAgent("analysis_agent", "Analysis Specialist", trace_client, registry)
    synthesis = SynthesisAgent("synthesis_agent", "Synthesis Specialist", trace_client, registry)

    registry.register(coordinator)
    registry.register(research)
    registry.register(analysis)
    registry.register(synthesis)
    print()

    # Execute A2A workflow
    print("=" * 70)
    print("  🚀 Starting A2A Workflow")
    print("=" * 70)

    # Main task
    task = {
        "topic": "Impact of AI on software development",
        "complexity": "high",
        "deadline": "urgent"
    }

    print(f"\n📋 Main Task: {task['topic']}")

    # Coordinator processes the task (which triggers A2A communication)
    with trace_client.span("A2A Workflow Execution", "workflow"):
        final_result = coordinator.process(task)

    # Complete trace
    stats = registry.get_stats()
    trace_client.complete_trace(
        status="completed",
        summary={
            "task": task["topic"],
            "total_agents": stats["total_agents"],
            "total_messages": stats["total_messages"],
            "result": final_result["status"]
        }
    )

    # Show results
    print()
    print("=" * 70)
    print("  ✅ A2A Workflow Complete!")
    print("=" * 70)
    print()
    print("📊 System Statistics:")
    print(f"  Agents: {stats['total_agents']}")
    print(f"  Messages exchanged: {stats['total_messages']}")
    print()
    print("🤖 Agent Activity:")
    for agent_id, info in stats['agents'].items():
        print(f"  {agent_id}:")
        print(f"    Role: {info['role']}")
        print(f"    Messages sent: {info['messages_sent']}")
        print(f"    Messages received: {info['messages_received']}")
    print()
    print("📁 Trace Information:")
    print(f"  Trace ID: {trace_id}")
    print(f"  Location: {storage_dir}/{trace_id}")
    print()
    print("🔍 View trace:")
    print(f"  cat {storage_dir}/{trace_id}/trace.json | python3 -m json.tool")
    print()
    print("💡 This demonstrates:")
    print("  ✓ Multiple agents communicating")
    print("  ✓ Task delegation and coordination")
    print("  ✓ Message passing between agents")
    print("  ✓ Full tracing of all A2A interactions")
    print()


if __name__ == "__main__":
    main()
