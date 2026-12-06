"""A2A Traced - Observability wrapper for a2a-python SDK."""

from a2a_traced.decision_models import AgentDecision, DecisionCriteria, LLMContext
from a2a_traced.context_propagation import (
    set_current_trace_id,
    get_current_trace_id,
    push_span,
    pop_span,
    get_current_span,
    get_span_stack,
    clear_trace_context,
)
from a2a_traced.context_capture import LLMContextCaptureMixin
from a2a_traced.decorators import (
    traced_agent,
    traced_function,
    traced_tool,
    traced_llm_call,
)
from a2a_traced.fail_safe import FailSafeTraceClient
from a2a_traced.exporters import JaegerExporter
from a2a_traced.langchain_integration import ComprehensiveTracingCallback
from a2a_traced.workflow import traced_workflow

__version__ = "1.0.0"
__all__ = [
    "AgentDecision",
    "DecisionCriteria",
    "LLMContext",
    "LLMContextCaptureMixin",
    "set_current_trace_id",
    "get_current_trace_id",
    "push_span",
    "pop_span",
    "get_current_span",
    "get_span_stack",
    "clear_trace_context",
    "traced_agent",
    "traced_function",
    "traced_tool",
    "traced_llm_call",
    "traced_workflow",
    "FailSafeTraceClient",
    "JaegerExporter",
    "ComprehensiveTracingCallback",
]
