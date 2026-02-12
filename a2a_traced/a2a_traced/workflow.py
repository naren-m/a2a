"""Workflow context manager for unified multi-agent tracing.

This module provides the traced_workflow context manager that handles
trace lifecycle management for multi-agent workflows. It automatically:
- Creates a new trace if none exists
- Propagates existing trace context to nested workflows
- Handles trace completion and error scenarios
- Cleans up context when workflow completes
"""

from contextlib import asynccontextmanager
from typing import Optional, Dict, Any

from agent_tracer import TraceClient
from a2a_traced.context_propagation import (
    get_current_trace_id,
    set_current_trace_id,
    clear_trace_context,
)


@asynccontextmanager
async def traced_workflow(
    trace_client: TraceClient,
    workflow_name: str,
    metadata: Optional[Dict[str, Any]] = None,
    trigger_type: str = "multi_agent_workflow"
):
    """Context manager for unified multi-agent workflow tracing.

    This context manager handles trace lifecycle for multi-agent workflows:
    - If a trace context already exists, reuses it (for nested workflows)
    - Otherwise, creates a new trace and propagates context
    - Ensures proper cleanup when workflow completes

    Args:
        trace_client: TraceClient instance for trace management
        workflow_name: Human-readable name for the workflow
        metadata: Optional metadata dict for the trace
        trigger_type: Type of trigger that started the workflow

    Yields:
        str: The trace ID for this workflow

    Example:
        ```python
        async with traced_workflow(
            trace_client,
            workflow_name="Authentication Feature Design",
            metadata={
                "scenario": "auth_design",
                "agents": ["coordinator", "research", "analysis"]
            }
        ) as trace_id:
            # Run agents - they automatically participate in this trace
            result = await coordinator.run({"task": "Design auth system"})
        ```
    """
    # Check if we're already in a traced workflow context
    existing_trace = get_current_trace_id()

    if existing_trace:
        # Nested workflow - reuse existing trace context
        yield existing_trace
        return

    # Start new trace for this workflow
    trace_id = trace_client.start_trace(
        trigger_type=trigger_type,
        triggered_by=workflow_name,
        metadata={
            "workflow_name": workflow_name,
            **(metadata or {})
        }
    )

    # Set trace context for this workflow
    set_current_trace_id(trace_id)

    try:
        # Yield control to workflow code
        yield trace_id

    except Exception as e:
        # Handle workflow errors - complete trace with failure status
        trace_client.complete_trace(
            status="failed",
            summary={
                "error": str(e),
                "error_type": type(e).__name__,
                "workflow_name": workflow_name
            }
        )
        raise

    else:
        # Workflow completed successfully
        trace_client.complete_trace(
            status="completed",
            summary={
                "workflow_name": workflow_name,
                "status": "success",
                **(metadata or {})
            }
        )

    finally:
        # Always clean up trace context when exiting
        clear_trace_context()
