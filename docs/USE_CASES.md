# Agent Tracer Use Cases

This library works with **any agent system**. Here are common examples:

## 1. Root Cause Analysis (RCA)

```python
# Start RCA investigation
trace_id = client.start_trace(
    trigger_type="webhook",
    triggered_by="jenkins",
    metadata={
        "job_id": "auth-service-integration-tests",
        "build_number": 1234,
        "test_suite": "integration",
        "failure_timestamp": "2026-02-07T10:00:00Z"
    }
)

# Data collection phase
with client.span("Data Collection", "phase"):
    with client.span("Test Identifier Agent", "agent"):
        client.add_step("Query Jenkins API", "tool_call",
                       {"job_id": "..."}, {"tests_found": 45})

# Analysis phase
with client.span("Analysis", "phase"):
    with client.span("Git Tracker Agent", "agent"):
        client.add_decision(
            name="Identify Suspicious Commit",
            reasoning="Commit abc123 modified auth 2h before failure",
            criteria=[{"factor": "temporal_proximity", "score": 0.95}],
            final_score=0.84
        )

client.complete_trace("completed", {
    "custom_metrics": {
        "confidence_score": 0.82,
        "root_cause": "NullPointerException"
    }
})
```

## 2. Monitoring & Alerting

```python
# Alert triggered
trace_id = client.start_trace(
    trigger_type="alert",
    triggered_by="prometheus",
    metadata={
        "alert_name": "HighCPUUsage",
        "severity": "critical",
        "instance": "prod-server-03",
        "threshold_exceeded": 95.0,
        "alert_labels": {"env": "production", "service": "api"}
    }
)

# Investigation workflow
with client.span("Alert Investigation", "workflow"):
    with client.span("Metric Collection Agent", "agent"):
        client.add_artifact("CPU Metrics", "metric", {
            "timestamps": [...],
            "cpu_values": [...]
        })

    with client.span("Anomaly Detection Agent", "agent"):
        client.add_decision(
            name="Identify Anomaly Cause",
            reasoning="Spike correlates with deployment event",
            criteria=[{"factor": "temporal_correlation", "score": 0.9}],
            final_score=0.9
        )

client.complete_trace("completed", {
    "custom_metrics": {
        "anomaly_detected": True,
        "root_cause": "recent_deployment"
    }
})
```

## 3. CI/CD Pipeline

```python
# Commit pushed
trace_id = client.start_trace(
    trigger_type="commit",
    triggered_by="developer@example.com",
    metadata={
        "repo": "myorg/myrepo",
        "commit_sha": "abc123def456",
        "branch": "main",
        "commit_message": "Add new feature"
    }
)

# Pipeline stages
with client.span("Build Stage", "pipeline_stage"):
    client.add_step("Compile Code", "build", {}, {"status": "success"})

with client.span("Test Stage", "pipeline_stage"):
    client.add_step("Run Unit Tests", "test", {}, {"passed": 45, "failed": 0})

with client.span("Deploy Stage", "pipeline_stage"):
    client.add_step("Deploy to Production", "deploy", {}, {"deployed_to": "prod"})

client.complete_trace("completed", {
    "custom_metrics": {
        "build_duration_sec": 120,
        "tests_passed": True
    }
})
```

## 4. Custom Orchestration System

```python
# User request
trace_id = client.start_trace(
    trigger_type="api_request",
    triggered_by="user_123",
    metadata={
        "request_id": "req_xyz789",
        "endpoint": "/api/process-document",
        "document_id": "doc_456"
    }
)

# Processing workflow
with client.span("Document Processing", "workflow"):
    with client.span("OCR Agent", "agent"):
        client.add_artifact("Extracted Text", "evidence", {"text": "..."})

    with client.span("Classification Agent", "agent"):
        client.add_decision(
            name="Classify Document Type",
            reasoning="Keywords match invoice pattern",
            criteria=[{"factor": "keyword_match", "score": 0.92}],
            final_score=0.92
        )

client.complete_trace("completed", {
    "custom_metrics": {
        "document_type": "invoice",
        "processing_time_ms": 3500
    }
})
```

## Querying Traces by Metadata

```python
# RCA system - find traces by job
traces = backend.query_traces_by_metadata("job_id", "auth-service")

# Monitoring - find traces by alert
traces = backend.query_traces_by_metadata("alert_name", "HighCPU")

# CI/CD - find traces by repo
traces = backend.query_traces_by_metadata("repo", "myorg/myrepo")
```
