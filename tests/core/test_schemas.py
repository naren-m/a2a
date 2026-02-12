from agent_tracer.core.schemas import Trace, TriggerInfo


def test_trace_creation_minimal():
    """Test creating trace with minimal required fields"""
    trace = Trace(
        trace_id="trace_test123",
        trigger=TriggerInfo(
            type="manual",
            source="user",
            triggered_by="test@example.com"
        ),
        metadata={"custom_field": "custom_value"}
    )

    assert trace.trace_id == "trace_test123"
    assert trace.status == "running"
    assert trace.trigger.type == "manual"
    assert trace.metadata["custom_field"] == "custom_value"
    assert trace.spans == []


def test_trace_with_any_metadata():
    """Test that trace accepts arbitrary metadata"""
    # Example 1: RCA use case
    rca_trace = Trace(
        trace_id="trace_rca",
        trigger=TriggerInfo(type="webhook", source="jenkins", triggered_by="jenkins-bot"),
        metadata={
            "job_id": "auth-service-tests",
            "build_number": 456,
            "failure_timestamp": "2026-02-07T10:00:00Z",
            "test_suite": "integration"
        }
    )
    assert rca_trace.metadata["job_id"] == "auth-service-tests"

    # Example 2: Monitoring use case
    monitoring_trace = Trace(
        trace_id="trace_monitor",
        trigger=TriggerInfo(type="alert", source="prometheus", triggered_by="alertmanager"),
        metadata={
            "alert_name": "HighCPUUsage",
            "severity": "critical",
            "instance": "prod-server-03",
            "threshold_exceeded": 95.0
        }
    )
    assert monitoring_trace.metadata["severity"] == "critical"

    # Example 3: CI/CD use case
    cicd_trace = Trace(
        trace_id="trace_cicd",
        trigger=TriggerInfo(type="commit", source="github", triggered_by="developer@example.com"),
        metadata={
            "repo": "myorg/myrepo",
            "commit_sha": "abc123def456",
            "branch": "main",
            "pipeline_stage": "deploy"
        }
    )
    assert cicd_trace.metadata["commit_sha"] == "abc123def456"


def test_trigger_info_generic():
    """Test generic trigger structure"""
    trigger = TriggerInfo(
        type="api_request",
        source="external_system",
        triggered_by="api_client_xyz"
    )

    assert trigger.type == "api_request"
    assert trigger.source == "external_system"


def test_span_creation():
    """Test Span model creation and validation"""
    from agent_tracer import Span

    span = Span(
        span_id="span_123",
        trace_id="trace_456",
        name="Test Span",
        type="test"
    )

    assert span.span_id == "span_123"
    assert span.trace_id == "trace_456"
    assert span.name == "Test Span"
    assert span.status == "running"  # Default value
    assert span.parent_span_id is None
    assert len(span.steps) == 0
    assert len(span.artifacts) == 0


def test_step_creation():
    """Test Step model creation and validation"""
    from agent_tracer import Step

    step = Step(
        span_id="span_123",
        step_type="action",
        name="Test Step",
        input={"key": "value"},
        output={"result": 42}
    )

    assert step.span_id == "span_123"
    assert step.step_type == "action"
    assert step.name == "Test Step"
    assert step.status == "completed"  # Default value
    assert step.input == {"key": "value"}
    assert step.output == {"result": 42}
    assert step.step_id.startswith("step_")


def test_artifact_creation():
    """Test Artifact model creation and validation"""
    from agent_tracer import Artifact, StorageInfo

    storage = StorageInfo(
        strategy="inline",
        size_bytes=100
    )

    artifact = Artifact(
        trace_id="trace_123",
        span_id="span_456",
        name="Test Artifact",
        artifact_type="logs",
        storage=storage,
        content={"log": "test data"}
    )

    assert artifact.trace_id == "trace_123"
    assert artifact.span_id == "span_456"
    assert artifact.name == "Test Artifact"
    assert artifact.artifact_type == "logs"
    assert artifact.storage.strategy == "inline"
    assert artifact.content == {"log": "test data"}
    assert artifact.artifact_id.startswith("artifact_")


def test_storage_info_creation():
    """Test StorageInfo model creation and validation"""
    from agent_tracer import StorageInfo

    # Inline storage
    inline = StorageInfo(
        strategy="inline",
        size_bytes=500
    )
    assert inline.strategy == "inline"
    assert inline.size_bytes == 500
    assert inline.location is None

    # External storage
    external = StorageInfo(
        strategy="external_ref",
        location="trace_123/artifacts/artifact_456.txt",
        size_bytes=15000,
        checksum="sha256:abc123"
    )
    assert external.strategy == "external_ref"
    assert external.location == "trace_123/artifacts/artifact_456.txt"
    assert external.checksum == "sha256:abc123"


def test_serialization_round_trip():
    """Test model_dump() and model_validate() work correctly"""
    from agent_tracer import Trace, TriggerInfo

    # Create a trace
    trigger = TriggerInfo(
        type="test",
        source="pytest",
        triggered_by="test_user"
    )

    trace = Trace(
        trace_id="trace_test",
        trigger=trigger,
        metadata={"test_key": "test_value"}
    )

    # Serialize with mode='json' to convert datetimes
    trace_dict = trace.model_dump(mode='json')

    # Verify serialization
    assert trace_dict["trace_id"] == "trace_test"
    assert trace_dict["trigger"]["type"] == "test"
    assert trace_dict["metadata"]["test_key"] == "test_value"
    assert isinstance(trace_dict["created_at"], str)  # Datetime serialized as string

    # Deserialize (note: this creates a new instance from dict)
    trace_restored = Trace.model_validate(trace_dict)

    assert trace_restored.trace_id == "trace_test"
    assert trace_restored.trigger.type == "test"
    assert trace_restored.metadata["test_key"] == "test_value"
