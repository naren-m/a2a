"""Test that all public API items can be imported."""

import pytest


def test_import_decorators():
    """Test importing decorator functions."""
    from a2a_traced import traced_agent, traced_function, traced_tool, traced_llm_call

    assert traced_agent is not None
    assert traced_function is not None
    assert traced_tool is not None
    assert traced_llm_call is not None
    assert callable(traced_agent)
    assert callable(traced_function)
    assert callable(traced_tool)
    assert callable(traced_llm_call)


def test_import_models():
    """Test importing data models."""
    from a2a_traced import AgentDecision, DecisionCriteria, LLMContext

    assert AgentDecision is not None
    assert DecisionCriteria is not None
    assert LLMContext is not None


def test_import_utilities():
    """Test importing utility classes."""
    from a2a_traced import LLMContextCaptureMixin, FailSafeTraceClient

    assert LLMContextCaptureMixin is not None
    assert FailSafeTraceClient is not None


def test_import_context_functions():
    """Test importing context management functions."""
    from a2a_traced import (
        set_current_trace_id,
        get_current_trace_id,
        push_span,
        pop_span,
        get_current_span,
    )

    assert set_current_trace_id is not None
    assert get_current_trace_id is not None
    assert push_span is not None
    assert pop_span is not None
    assert get_current_span is not None
    assert callable(set_current_trace_id)
    assert callable(get_current_trace_id)
    assert callable(push_span)
    assert callable(pop_span)
    assert callable(get_current_span)


def test_all_exports():
    """Test that all public API items are listed in __all__."""
    import a2a_traced

    expected_exports = [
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
        "traced_agent",
        "traced_function",
        "traced_tool",
        "traced_llm_call",
        "FailSafeTraceClient",
    ]

    assert hasattr(a2a_traced, "__all__")
    assert set(a2a_traced.__all__) == set(expected_exports)


def test_version_info():
    """Test that version information is available."""
    import a2a_traced

    assert hasattr(a2a_traced, "__version__")
    assert isinstance(a2a_traced.__version__, str)
    assert len(a2a_traced.__version__) > 0


def test_import_from_package():
    """Test importing everything from package root."""
    from a2a_traced import (
        AgentDecision,
        DecisionCriteria,
        LLMContext,
        LLMContextCaptureMixin,
        FailSafeTraceClient,
        set_current_trace_id,
        get_current_trace_id,
        push_span,
        pop_span,
        get_current_span,
        get_span_stack,
        traced_agent,
        traced_function,
        traced_tool,
        traced_llm_call,
    )

    # Verify all imports are not None
    items = [
        AgentDecision,
        DecisionCriteria,
        LLMContext,
        LLMContextCaptureMixin,
        FailSafeTraceClient,
        set_current_trace_id,
        get_current_trace_id,
        push_span,
        pop_span,
        get_current_span,
        get_span_stack,
        traced_agent,
        traced_function,
        traced_tool,
        traced_llm_call,
    ]

    for item in items:
        assert item is not None


def test_wildcard_import():
    """Test that wildcard import works correctly."""
    # Import using wildcard
    namespace = {}
    exec("from a2a_traced import *", namespace)

    # Check that all expected items are in namespace
    expected = [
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
        "traced_agent",
        "traced_function",
        "traced_tool",
        "traced_llm_call",
        "FailSafeTraceClient",
    ]

    for name in expected:
        assert name in namespace, f"{name} not found in wildcard import"
        assert namespace[name] is not None
