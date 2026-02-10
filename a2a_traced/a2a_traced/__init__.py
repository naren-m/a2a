"""A2A Traced - Observability wrapper for a2a-python SDK."""

from a2a_traced.decision_models import AgentDecision, DecisionCriteria, LLMContext
from a2a_traced.context_propagation import (
    set_current_trace_id,
    get_current_trace_id,
    push_span,
    pop_span,
    get_current_span,
    get_span_stack,
)
from a2a_traced.context_capture import LLMContextCaptureMixin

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
]
