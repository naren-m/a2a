"""
Agent-to-Agent (A2A) Communication System

A multi-agent system where agents communicate, coordinate, and help each other
solve complex tasks with full tracing support.
"""

__version__ = "1.0.0"

from a2a.a2a_system import (
    BaseAgent,
    CoordinatorAgent,
    ResearchAgent,
    AnalysisAgent,
    SynthesisAgent,
    AgentRegistry,
    Message,
    MessageType,
)

__all__ = [
    "BaseAgent",
    "CoordinatorAgent",
    "ResearchAgent",
    "AnalysisAgent",
    "SynthesisAgent",
    "AgentRegistry",
    "Message",
    "MessageType",
]
