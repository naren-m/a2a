import pytest
from datetime import datetime
from unittest.mock import Mock

from agent_tracer.core.trace_client import TraceClient


def test_start_trace_rca_use_case():
    """Test starting trace for RCA use case"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="webhook",
        triggered_by="jenkins",
        metadata={
            "job_id": "auth-service-tests",
            "build_number": 456,
            "test_suite": "integration"
        }
    )

    assert trace_id.startswith("trace_")
    assert client.get_current_trace()["metadata"]["job_id"] == "auth-service-tests"
    storage.write_trace_metadata.assert_called_once()


def test_start_trace_monitoring_use_case():
    """Test starting trace for monitoring use case"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="alert",
        triggered_by="prometheus",
        metadata={
            "alert_name": "HighCPUUsage",
            "severity": "critical",
            "instance": "prod-server-03"
        }
    )

    assert client.get_current_trace()["metadata"]["alert_name"] == "HighCPUUsage"
    assert client.get_current_trace()["metadata"]["severity"] == "critical"


def test_start_trace_cicd_use_case():
    """Test starting trace for CI/CD use case"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="commit",
        triggered_by="developer@example.com",
        metadata={
            "repo": "myorg/myrepo",
            "commit_sha": "abc123",
            "branch": "main"
        }
    )

    assert client.get_current_trace()["metadata"]["repo"] == "myorg/myrepo"


def test_span_context_manager_success():
    """Test span context manager with successful execution"""
    storage = Mock()
    client = TraceClient(storage)

    # Start trace first
    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "span_success"}
    )

    # Use span context manager
    with client.span("test_span", "test_type", agent_metadata={"key": "value"}) as span:
        assert span["status"] == "running"
        assert span["name"] == "test_span"
        assert span["type"] == "test_type"
        assert span["agent_metadata"] == {"key": "value"}
        assert "span_id" in span
        assert span["trace_id"] == trace_id

    # Verify span was completed successfully
    assert client.get_current_trace()["spans"][0]["status"] == "completed"
    assert client.get_current_trace()["spans"][0]["duration_ms"] >= 0
    assert "end_time" in client.get_current_trace()["spans"][0]
    storage.write_span.assert_called_once()


def test_span_context_manager_with_exception():
    """Test span context manager handles exceptions properly"""
    storage = Mock()
    client = TraceClient(storage)

    # Start trace first
    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "span_exception"}
    )

    # Use span context manager with exception
    with pytest.raises(ValueError):
        with client.span("error_span", "test_type") as span:
            assert span["status"] == "running"
            raise ValueError("Test error")

    # Verify span was marked as failed
    assert client.get_current_trace()["spans"][0]["status"] == "failed"
    assert client.get_current_trace()["spans"][0]["error"]["type"] == "ValueError"
    assert client.get_current_trace()["spans"][0]["error"]["message"] == "Test error"
    assert "duration_ms" in client.get_current_trace()["spans"][0]
    assert "end_time" in client.get_current_trace()["spans"][0]
    storage.write_span.assert_called_once()


def test_nested_spans():
    """Test nested span hierarchy"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "nested_spans"}
    )

    with client.span("parent_span", "parent") as parent:
        parent_id = parent["span_id"]

        with client.span("child_span", "child") as child:
            assert child["parent_span_id"] == parent_id

    # Verify both spans were created (child completes first, then parent)
    assert len(client.get_current_trace()["spans"]) == 2
    assert client.get_current_trace()["spans"][0]["name"] == "child_span"
    assert client.get_current_trace()["spans"][1]["name"] == "parent_span"
    assert client.get_current_trace()["spans"][0]["parent_span_id"] == parent_id
    assert storage.write_span.call_count == 2


def test_add_step():
    """Test adding steps to active span"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "add_step"}
    )

    with client.span("test_span", "test_type") as span:
        step_data = client.add_step(
            name="test_step",
            step_type="analysis",
            input_data={"query": "SELECT * FROM users"},
            output_data={"rows": 10, "time_ms": 45}
        )

        assert "step_id" in step_data
        assert step_data["name"] == "test_step"
        assert step_data["step_type"] == "analysis"
        assert step_data["status"] == "completed"
        assert step_data["input"]["query"] == "SELECT * FROM users"
        assert step_data["output"]["rows"] == 10
        assert step_data["span_id"] == span["span_id"]

        # Verify step was added to span
        assert len(span["steps"]) == 1
        assert span["steps"][0] == step_data


def test_add_step_without_active_span():
    """Test add_step raises error when no active span"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "no_span"}
    )

    with pytest.raises(ValueError, match="No active span"):
        client.add_step(
            name="orphan_step",
            step_type="test",
            input_data={},
            output_data={}
        )


def test_add_artifact_inline():
    """Test adding small artifact (inline storage)"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "inline_artifact"}
    )

    with client.span("test_span", "test_type") as span:
        artifact_id = client.add_artifact(
            name="test_logs",
            artifact_type="logs",
            content={"log_entries": ["entry1", "entry2"]},
            metadata={"source": "app.log"}
        )

        assert artifact_id.startswith("artifact_")

        # Verify artifact was added to span
        assert len(span["artifacts"]) == 1
        artifact = span["artifacts"][0]
        assert artifact["artifact_id"] == artifact_id
        assert artifact["name"] == "test_logs"
        assert artifact["artifact_type"] == "logs"
        assert artifact["storage"]["strategy"] == "inline"
        assert artifact["content"]["log_entries"] == ["entry1", "entry2"]
        assert artifact["metadata"]["source"] == "app.log"


def test_add_artifact_external():
    """Test adding large artifact (external storage)"""
    storage = Mock()
    storage.upload_artifact.return_value = "s3://bucket/artifacts/large_artifact"
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "external_artifact"}
    )

    # Create large content (>10KB)
    large_content = {"data": "x" * 12000}

    with client.span("test_span", "test_type") as span:
        artifact_id = client.add_artifact(
            name="large_logs",
            artifact_type="logs",
            content=large_content
        )

        # Verify artifact uses external storage
        artifact = span["artifacts"][0]
        assert artifact["storage"]["strategy"] == "external_ref"
        assert artifact["storage"]["location"] == "s3://bucket/artifacts/large_artifact"
        assert artifact["content"] is None
        assert "preview" in artifact
        storage.upload_artifact.assert_called_once()


def test_add_artifact_without_active_span():
    """Test add_artifact raises error when no active span"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "no_span"}
    )

    with pytest.raises(ValueError, match="No active span"):
        client.add_artifact(
            name="orphan_artifact",
            artifact_type="logs",
            content={"data": "test"}
        )


def test_add_decision():
    """Test adding decision point"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "decision"}
    )

    with client.span("test_span", "test_type") as span:
        decision = client.add_decision(
            name="choose_algorithm",
            reasoning="Selected quicksort due to small dataset size",
            criteria=["dataset_size<1000", "memory_available>100MB"],
            final_score=0.85
        )

        assert decision["name"] == "choose_algorithm"
        assert decision["step_type"] == "decision"
        assert decision["output"]["reasoning"] == "Selected quicksort due to small dataset size"
        assert decision["output"]["final_score"] == 0.85
        assert len(decision["output"]["criteria"]) == 2
        assert "decision_logic" in decision["output"]


def test_complete_trace():
    """Test completing a trace"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "complete"}
    )

    # Add some spans
    with client.span("span1", "test") as span1:
        pass

    with client.span("span2", "test") as span2:
        pass

    # Complete the trace
    completed_id = client.complete_trace(
        status="success",
        summary={"result": "all tests passed"}
    )

    assert completed_id == trace_id
    assert client.get_current_trace()["status"] == "success"
    assert "completed_at" in client.get_current_trace()
    assert "duration_ms" in client.get_current_trace()
    assert client.get_current_trace()["summary"]["total_spans"] == 2
    assert client.get_current_trace()["summary"]["failed_spans"] == 0
    assert client.get_current_trace()["summary"]["result"] == "all tests passed"
    storage.finalize_trace.assert_called_once()


def test_complete_trace_with_failures():
    """Test completing trace with failed spans"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "failures"}
    )

    # Add successful span
    with client.span("success_span", "test") as span1:
        pass

    # Add failed span
    try:
        with client.span("failed_span", "test") as span2:
            raise RuntimeError("Test failure")
    except RuntimeError:
        pass

    # Complete the trace
    completed_id = client.complete_trace(
        status="partial_failure",
        summary={"result": "1 of 2 tests failed"}
    )

    assert client.get_current_trace()["summary"]["total_spans"] == 2
    assert client.get_current_trace()["summary"]["failed_spans"] == 1


def test_timezone_aware_timestamps():
    """Test that all timestamps are timezone-aware"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "timezone"}
    )

    with client.span("test_span", "test_type") as span:
        client.add_step(
            name="test_step",
            step_type="test",
            input_data={},
            output_data={}
        )

        client.add_artifact(
            name="test_artifact",
            artifact_type="logs",
            content={"data": "test"}
        )

    # Verify all timestamps can be parsed as timezone-aware
    span_data = client.get_current_trace()["spans"][0]

    # Test start_time is timezone-aware
    start_time = datetime.fromisoformat(span_data["start_time"])
    assert start_time.tzinfo is not None

    # Test end_time is timezone-aware
    end_time = datetime.fromisoformat(span_data["end_time"])
    assert end_time.tzinfo is not None

    # Test step timestamp is timezone-aware
    step_time = datetime.fromisoformat(span_data["steps"][0]["start_time"])
    assert step_time.tzinfo is not None

    # Test artifact timestamp is timezone-aware
    artifact_time = datetime.fromisoformat(span_data["artifacts"][0]["created_at"])
    assert artifact_time.tzinfo is not None


def test_duration_calculation():
    """Test duration calculation works with timezone-aware datetimes"""
    storage = Mock()
    client = TraceClient(storage)

    trace_id = client.start_trace(
        trigger_type="test",
        triggered_by="pytest",
        metadata={"test": "duration"}
    )

    with client.span("test_span", "test_type") as span:
        import time
        time.sleep(0.01)  # Sleep for at least 10ms

    # Verify duration was calculated correctly
    span_data = client.get_current_trace()["spans"][0]
    assert "duration_ms" in span_data
    assert span_data["duration_ms"] >= 10  # At least 10ms

    # Complete trace and verify trace duration
    client.complete_trace(status="success", summary={})
    assert "duration_ms" in client.get_current_trace()
    assert client.get_current_trace()["duration_ms"] >= 0
