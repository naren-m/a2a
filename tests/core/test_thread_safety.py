"""
Tests for thread safety of TraceClient using contextvars.

Verifies that concurrent agents can run in separate threads without
corrupting each other's trace data.
"""

import threading
import time
from unittest.mock import Mock

import pytest

from agent_tracer import TraceClient


def test_concurrent_traces_isolated():
    """Verify two threads don't corrupt each other's traces"""
    storage = Mock()
    client = TraceClient(storage)

    results = []
    errors = []

    def run_agent(agent_id: str, delay: float = 0):
        """Run an agent with trace in a thread"""
        try:
            # Start trace
            trace_id = client.start_trace(
                trigger_type="concurrent_test",
                triggered_by=agent_id,
                metadata={"agent_id": agent_id, "run": 1}
            )

            # Add some work with delay to interleave operations
            with client.span(f"Phase 1 - Agent {agent_id}", "phase"):
                time.sleep(delay)
                client.add_step(
                    f"Step 1 from {agent_id}",
                    "action",
                    {"input": agent_id},
                    {"output": f"result_{agent_id}_1"}
                )

            with client.span(f"Phase 2 - Agent {agent_id}", "phase"):
                time.sleep(delay)
                client.add_step(
                    f"Step 2 from {agent_id}",
                    "action",
                    {"input": agent_id},
                    {"output": f"result_{agent_id}_2"}
                )

            # Complete trace
            client.complete_trace("completed", {"agent_result": agent_id})

            # Verify our trace has correct data
            current_trace = client.get_current_trace()
            assert current_trace is not None
            assert current_trace["metadata"]["agent_id"] == agent_id
            assert current_trace["status"] == "completed"
            assert len(current_trace["spans"]) == 2

            # Verify all spans belong to this agent
            for span in current_trace["spans"]:
                assert agent_id in span["name"]

            results.append((agent_id, trace_id, current_trace["metadata"]["agent_id"]))

        except Exception as e:
            errors.append((agent_id, str(e)))

    # Run two agents concurrently with slight delays to interleave operations
    thread1 = threading.Thread(target=run_agent, args=("agent_1", 0.01))
    thread2 = threading.Thread(target=run_agent, args=("agent_2", 0.01))

    thread1.start()
    thread2.start()
    thread1.join()
    thread2.join()

    # Verify no errors occurred
    assert len(errors) == 0, f"Errors occurred: {errors}"

    # Verify both traces completed successfully
    assert len(results) == 2, f"Expected 2 results, got {len(results)}"

    # Verify traces are different
    agent_ids = [r[0] for r in results]
    assert "agent_1" in agent_ids
    assert "agent_2" in agent_ids

    # Verify trace IDs are unique
    trace_ids = [r[1] for r in results]
    assert trace_ids[0] != trace_ids[1]

    # Verify each agent's trace has correct metadata
    for agent_id, trace_id, metadata_agent_id in results:
        assert agent_id == metadata_agent_id, \
            f"Agent {agent_id} trace was corrupted with {metadata_agent_id}"


def test_many_concurrent_traces():
    """Test many concurrent threads to stress test thread safety"""
    storage = Mock()
    client = TraceClient(storage)

    num_agents = 10
    results = []
    errors = []

    def run_agent(agent_id: str):
        """Run an agent with minimal trace"""
        try:
            trace_id = client.start_trace(
                trigger_type="stress_test",
                triggered_by=f"agent_{agent_id}",
                metadata={"agent_id": agent_id, "test": "stress"}
            )

            with client.span(f"Work {agent_id}", "work"):
                # Verify metadata is correct during execution
                current_trace = client.get_current_trace()
                assert current_trace["metadata"]["agent_id"] == agent_id

            client.complete_trace("completed", {})

            results.append((agent_id, trace_id))

        except Exception as e:
            errors.append((agent_id, str(e)))

    # Launch many threads
    threads = [
        threading.Thread(target=run_agent, args=(str(i),))
        for i in range(num_agents)
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    # Verify all succeeded
    assert len(errors) == 0, f"Errors occurred: {errors}"
    assert len(results) == num_agents

    # Verify all trace IDs are unique
    trace_ids = [r[1] for r in results]
    assert len(set(trace_ids)) == num_agents, "Some trace IDs were duplicated!"


def test_nested_spans_thread_isolation():
    """Verify nested spans in concurrent threads don't interfere"""
    storage = Mock()
    client = TraceClient(storage)

    results = []
    errors = []

    def run_agent_with_nesting(agent_id: str):
        """Run agent with nested spans"""
        try:
            trace_id = client.start_trace(
                trigger_type="nesting_test",
                triggered_by=agent_id,
                metadata={"agent_id": agent_id}
            )

            with client.span("Outer", "phase"):
                with client.span("Middle", "phase"):
                    with client.span("Inner", "phase"):
                        # Verify span stack depth
                        span_stack = client.get_span_stack()
                        assert len(span_stack) == 3

            client.complete_trace("completed", {})

            # Verify final trace structure
            current_trace = client.get_current_trace()
            assert len(current_trace["spans"]) == 3

            # Verify parent-child relationships
            spans_by_id = {s["span_id"]: s for s in current_trace["spans"]}
            outer = next(s for s in current_trace["spans"] if s["name"] == "Outer")
            middle = next(s for s in current_trace["spans"] if s["name"] == "Middle")
            inner = next(s for s in current_trace["spans"] if s["name"] == "Inner")

            assert outer["parent_span_id"] is None
            assert middle["parent_span_id"] == outer["span_id"]
            assert inner["parent_span_id"] == middle["span_id"]

            results.append(agent_id)

        except Exception as e:
            errors.append((agent_id, str(e)))

    # Run concurrent agents with nested spans
    threads = [
        threading.Thread(target=run_agent_with_nesting, args=(f"agent_{i}",))
        for i in range(5)
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    # Verify all succeeded
    assert len(errors) == 0, f"Errors occurred: {errors}"
    assert len(results) == 5


def test_context_isolation_after_completion():
    """Verify context is properly isolated even after trace completion"""
    storage = Mock()
    client = TraceClient(storage)

    results = []

    def run_and_complete(agent_id: str):
        """Complete a trace and verify context is isolated"""
        trace_id = client.start_trace(
            trigger_type="isolation_test",
            triggered_by=agent_id,
            metadata={"agent_id": agent_id}
        )

        with client.span("Work", "work"):
            pass

        completed_id = client.complete_trace("completed", {})

        # After completion, context should still be valid
        current_trace = client.get_current_trace()
        assert current_trace is not None
        assert current_trace["trace_id"] == trace_id
        assert current_trace["metadata"]["agent_id"] == agent_id

        results.append((agent_id, completed_id))

    threads = [
        threading.Thread(target=run_and_complete, args=(f"agent_{i}",))
        for i in range(3)
    ]

    for thread in threads:
        thread.start()

    for thread in threads:
        thread.join()

    assert len(results) == 3
