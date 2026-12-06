import json
import tempfile

import pytest
from unittest.mock import Mock

from agent_tracer.storage.storage_backend import TraceStorageBackend


@pytest.fixture
def temp_storage_dir():
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


@pytest.fixture
def mock_db():
    db = Mock()
    db.cursor = Mock(return_value=Mock())
    return db


def test_write_trace_metadata_rca(mock_db, temp_storage_dir):
    """Test writing RCA trace metadata"""
    backend = TraceStorageBackend(mock_db, temp_storage_dir)

    trace = {
        "trace_id": "trace_test123",
        "trigger": {"type": "webhook", "source": "jenkins", "triggered_by": "jenkins-bot", "triggered_at": "2026-02-07T09:59:00"},
        "metadata": {"job_id": "test-job", "build_number": 123},
        "created_at": "2026-02-07T10:00:00"
    }

    backend.write_trace_metadata("trace_test123", trace)

    cursor = mock_db.cursor.return_value
    cursor.execute.assert_called_once()

    # Verify JSONB metadata storage
    sql = cursor.execute.call_args[0][0]
    assert "INSERT INTO agent_tracer_traces" in sql
    assert "metadata" in sql  # JSONB column


def test_write_trace_metadata_monitoring(mock_db, temp_storage_dir):
    """Test writing monitoring trace metadata"""
    backend = TraceStorageBackend(mock_db, temp_storage_dir)

    trace = {
        "trace_id": "trace_monitor",
        "trigger": {"type": "alert", "source": "prometheus", "triggered_by": "alertmanager", "triggered_at": "2026-02-07T09:59:00"},
        "metadata": {"alert_name": "HighCPU", "severity": "critical"},
        "created_at": "2026-02-07T10:00:00"
    }

    backend.write_trace_metadata("trace_monitor", trace)

    # Verify it works with different metadata structure
    cursor = mock_db.cursor.return_value
    cursor.execute.assert_called_once()


def test_write_span(mock_db, temp_storage_dir):
    """Test writing span to database"""
    backend = TraceStorageBackend(mock_db, temp_storage_dir)

    span = {
        "span_id": "span_123",
        "trace_id": "trace_test",
        "parent_span_id": None,
        "name": "Test Span",
        "type": "test",
        "status": "completed",
        "start_time": "2026-02-07T10:00:00",
        "end_time": "2026-02-07T10:00:05",
        "duration_ms": 5000,
        "agent_metadata": {"agent_type": "test_agent"}
    }

    backend.write_span("trace_test", span)

    cursor = mock_db.cursor.return_value
    cursor.execute.assert_called_once()

    # Verify SQL contains span table name
    sql = cursor.execute.call_args[0][0]
    assert "INSERT INTO agent_tracer_spans" in sql


def test_upload_artifact(temp_storage_dir):
    """Test uploading artifact to disk storage"""
    backend = TraceStorageBackend(None, temp_storage_dir)  # No DB needed

    content = "Test artifact content with some data"
    location = backend.upload_artifact("trace_123", "artifact_456", content)

    # Verify relative path format (portable)
    assert location == "trace_123/artifacts/artifact_456.txt"

    # Verify file was actually written
    artifact_path = backend.storage_dir / location
    assert artifact_path.exists()
    assert artifact_path.read_text(encoding="utf-8") == content


def test_finalize_trace(mock_db, temp_storage_dir):
    """Test finalizing trace with summary"""
    backend = TraceStorageBackend(mock_db, temp_storage_dir)

    trace = {
        "trace_id": "trace_final",
        "status": "completed",
        "completed_at": "2026-02-07T10:05:00",
        "duration_ms": 300000,
        "summary": {
            "total_spans": 5,
            "failed_spans": 1,
            "extra": {"custom_metric": 42}
        }
    }

    backend.finalize_trace("trace_final", trace)

    # Verify database update was called
    cursor = mock_db.cursor.return_value
    cursor.execute.assert_called_once()

    sql = cursor.execute.call_args[0][0]
    assert "UPDATE agent_tracer_traces" in sql

    # Verify trace JSON was written to disk
    trace_file = backend.storage_dir / "trace_final" / "trace.json"
    assert trace_file.exists()


def test_get_trace_full_success(temp_storage_dir):
    """Test retrieving complete trace from disk"""
    backend = TraceStorageBackend(None, temp_storage_dir)

    # Create a trace file
    trace_dir = backend.storage_dir / "trace_retrieve"
    trace_dir.mkdir(parents=True)

    test_trace = {
        "trace_id": "trace_retrieve",
        "status": "completed",
        "spans": [{"span_id": "span_1"}]
    }

    trace_file = trace_dir / "trace.json"
    trace_file.write_text(json.dumps(test_trace), encoding="utf-8")

    # Retrieve it
    retrieved = backend.get_trace_full("trace_retrieve")

    assert retrieved["trace_id"] == "trace_retrieve"
    assert retrieved["status"] == "completed"
    assert len(retrieved["spans"]) == 1


def test_get_trace_full_missing_trace_raises(temp_storage_dir):
    """Test that missing trace raises TraceNotFoundError"""
    from agent_tracer.storage.storage_backend import TraceNotFoundError

    backend = TraceStorageBackend(None, temp_storage_dir)

    with pytest.raises(TraceNotFoundError) as exc_info:
        backend.get_trace_full("nonexistent_trace")

    assert "nonexistent_trace" in str(exc_info.value)


def test_query_traces_by_metadata_jsonb(mock_db, temp_storage_dir):
    """Test querying traces with JSONB containment"""
    backend = TraceStorageBackend(mock_db, temp_storage_dir)

    # Mock database results
    cursor = mock_db.cursor.return_value
    cursor.fetchall.return_value = [
        ("trace_1", {"job_id": "test-job", "priority": 1}, "2026-02-07T10:00:00"),
        ("trace_2", {"job_id": "test-job", "priority": 2}, "2026-02-07T10:01:00")
    ]

    # Query by numeric value
    results = backend.query_traces_by_metadata("priority", 1)

    # Verify JSONB containment query was used
    sql = cursor.execute.call_args[0][0]
    assert "@>" in sql
    assert "::jsonb" in sql

    # Verify results
    assert len(results) == 2
    assert results[0]["trace_id"] == "trace_1"
