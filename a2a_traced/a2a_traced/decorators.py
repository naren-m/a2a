"""Decorators for adding tracing to a2a agents and functions."""

import functools
from typing import Optional
from agent_tracer import TraceClient
from a2a_traced.fail_safe import FailSafeTraceClient
from a2a_traced.context_capture import LLMContextCaptureMixin
from a2a_traced.context_propagation import (
    get_current_trace_id,
    set_current_trace_id,
    push_span,
    pop_span,
)


def traced_agent(trace_client: TraceClient, fail_safe: bool = True):
    """Decorator that adds tracing to a2a Agent classes.

    Args:
        trace_client: TraceClient instance for logging
        fail_safe: If True, tracing errors won't break the agent

    Usage:
        @traced_agent(trace_client)
        class MyAgent(Agent):
            async def run(self, task):
                return result
    """
    def decorator(agent_class):
        # Wrap __init__ to inject callbacks for LangGraph agents
        original_init = agent_class.__init__

        @functools.wraps(original_init)
        def wrapped_init(self, *args, **kwargs):
            # Call original __init__
            original_init(self, *args, **kwargs)

            # If this is a LangGraph agent (has callbacks attribute), inject our callback
            if hasattr(self, 'callbacks') and isinstance(self.callbacks, list):
                from a2a_traced.langchain_integration import ComprehensiveTracingCallback

                # Create callback instance with the trace client
                callback = ComprehensiveTracingCallback(trace_client)

                # Insert at the front so it sees all events
                self.callbacks.insert(0, callback)

        agent_class.__init__ = wrapped_init

        # Wrap run method with tracing
        original_run = agent_class.run

        @functools.wraps(original_run)
        async def traced_run(self, task, **kwargs):
            # Wrap in fail-safe if requested
            tracer = FailSafeTraceClient(trace_client) if fail_safe else trace_client

            # Check if we're already in a workflow context
            existing_trace = get_current_trace_id()

            if existing_trace:
                # Workflow mode: participate in existing trace with a span
                span_ctx = None
                try:
                    # Create agent span within existing trace
                    span_ctx = tracer.span(f"{agent_class.__name__}", "agent")
                    span_ctx.__enter__()
                    push_span(span_ctx)

                    try:
                        # Capture context if available
                        if hasattr(self, '_capture_context'):
                            try:
                                context = self._capture_context((), {'task': task})
                                tracer.add_artifact(
                                    "Pre-Execution Context",
                                    "context",
                                    context.model_dump() if hasattr(context, 'model_dump') else str(context)
                                )
                            except Exception:
                                pass  # Don't fail on context capture

                        # Run agent
                        result = await original_run(self, task, **kwargs)

                        # Extract decision if result is AgentDecision
                        if hasattr(result, 'reasoning'):
                            try:
                                tracer.add_decision(
                                    name="Agent Decision",
                                    reasoning=result.reasoning,
                                    criteria=[
                                        {
                                            "factor": c.factor,
                                            "score": c.score,
                                            "weight": c.weight
                                        }
                                        for c in getattr(result, 'criteria', [])
                                    ],
                                    final_score=getattr(result, 'confidence', 1.0)
                                )
                            except Exception:
                                pass  # Don't fail on decision extraction

                        return result

                    finally:
                        # Clean up span context
                        pop_span()
                        if span_ctx:
                            span_ctx.__exit__(None, None, None)

                except Exception as e:
                    # Agent failed in workflow mode - span will be marked as error
                    if span_ctx:
                        span_ctx.__exit__(type(e), e, None)
                    raise

            else:
                # Standalone mode: create new trace (backward compatibility)
                trace_id = None
                try:
                    # Start trace
                    trace_id = tracer.start_trace(
                        trigger_type="a2a_task",
                        triggered_by=task.get("sender", "unknown") if isinstance(task, dict) else "unknown",
                        metadata={
                            "agent": agent_class.__name__,
                            "task_type": type(task).__name__
                        }
                    )

                    # Set context for nested calls
                    if trace_id:
                        set_current_trace_id(trace_id)

                    with tracer.span(f"{agent_class.__name__} Execution", "agent"):
                        # Capture context if available
                        if hasattr(self, '_capture_context'):
                            try:
                                context = self._capture_context((), {'task': task})
                                tracer.add_artifact(
                                    "Pre-Execution Context",
                                    "context",
                                    context.model_dump() if hasattr(context, 'model_dump') else str(context)
                                )
                            except Exception:
                                pass  # Don't fail on context capture

                        # Run agent
                        result = await original_run(self, task, **kwargs)

                        # Extract decision if result is AgentDecision
                        if hasattr(result, 'reasoning'):
                            try:
                                tracer.add_decision(
                                    name="Agent Decision",
                                    reasoning=result.reasoning,
                                    criteria=[
                                        {
                                            "factor": c.factor,
                                            "score": c.score,
                                            "weight": c.weight
                                        }
                                        for c in getattr(result, 'criteria', [])
                                    ],
                                    final_score=getattr(result, 'confidence', 1.0)
                                )
                            except Exception:
                                pass  # Don't fail on decision extraction

                    # Span exited - now complete trace
                    tracer.complete_trace(
                        status="completed",
                        summary={"result": "success"}
                    )
                    return result

                except Exception as e:
                    # Agent failed - trace the error
                    if trace_id:
                        tracer.complete_trace(
                            status="failed",
                            summary={"error": str(e), "type": type(e).__name__}
                        )
                    raise

        agent_class.run = traced_run
        return agent_class

    return decorator


def traced_function(trace_client: TraceClient, span_name: Optional[str] = None):
    """Decorator for tracing regular async functions.

    Args:
        trace_client: TraceClient instance
        span_name: Optional custom span name

    Usage:
        @traced_function(trace_client)
        async def my_function(arg):
            return result
    """
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            name = span_name or f"Function: {func.__name__}"

            with trace_client.span(name, "function"):
                return await func(*args, **kwargs)

        return wrapper
    return decorator


def traced_tool(trace_client: TraceClient):
    """Decorator for tracing tool executions.

    Args:
        trace_client: TraceClient instance

    Usage:
        @traced_tool(trace_client)
        async def search_web(query):
            return results
    """
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            with trace_client.span(f"Tool: {func.__name__}", "tool"):
                result = await func(*args, **kwargs)

                # Log as step
                trace_client.add_step(
                    name=func.__name__,
                    step_type="tool_execution",
                    input_data={"args": args, "kwargs": kwargs},
                    output_data={"result": result}
                )

                return result

        return wrapper
    return decorator


def traced_llm_call(trace_client: TraceClient, fail_safe: bool = True):
    """Decorator for tracing LLM calls with context capture and decision extraction.

    Captures context BEFORE the call (if agent has LLMContextCaptureMixin),
    extracts decision AFTER the call (if result is AgentDecision),
    and logs alternatives if available.

    Args:
        trace_client: TraceClient instance
        fail_safe: If True, tracing errors won't break the LLM call

    Usage:
        class MyAgent(LLMContextCaptureMixin):
            @traced_llm_call(trace_client)
            async def call_llm(self, prompt):
                return AgentDecision(...)
    """
    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            # Wrap in fail-safe if requested
            tracer = FailSafeTraceClient(trace_client) if fail_safe else trace_client

            with tracer.span(f"LLM Call: {func.__name__}", "llm"):
                # Capture context BEFORE call (if agent has mixin)
                if args and hasattr(args[0], '_capture_context'):
                    try:
                        context = args[0]._capture_context(args[1:], kwargs)
                        tracer.add_artifact(
                            "LLM Context",
                            "context",
                            context.model_dump() if hasattr(context, 'model_dump') else str(context)
                        )
                    except Exception:
                        pass  # Don't fail on context capture

                # Execute LLM call
                result = await func(*args, **kwargs)

                # Extract decision AFTER call (if result is AgentDecision)
                if hasattr(result, 'reasoning'):
                    try:
                        tracer.add_decision(
                            name=f"LLM Decision: {func.__name__}",
                            reasoning=result.reasoning,
                            criteria=[
                                {
                                    "factor": c.factor,
                                    "score": c.score,
                                    "weight": c.weight
                                }
                                for c in getattr(result, 'criteria', [])
                            ],
                            final_score=getattr(result, 'confidence', 1.0)
                        )

                        # Log alternatives if available
                        if hasattr(result, 'alternatives'):
                            try:
                                tracer.add_artifact(
                                    "Decision Alternatives",
                                    "alternatives",
                                    [alt.model_dump() if hasattr(alt, 'model_dump') else str(alt)
                                     for alt in result.alternatives]
                                )
                            except Exception:
                                pass  # Don't fail on alternatives logging

                    except Exception:
                        pass  # Don't fail on decision extraction

                return result

        return wrapper
    return decorator
