# Agent Tracer Generic Library - Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a generic, reusable Agent Tracer library that ANY agent system can use (not just RCA)

**Architecture:** Framework-agnostic tracing library with flexible metadata, generic storage schema, and zero domain-specific coupling. Works with any agent system: RCA, CI/CD, monitoring, orchestration, etc.

**Tech Stack:** Python 3.11+, PostgreSQL, FastAPI, Redis (optional), pytest

**Timeline:** 2 weeks (10 working days)

**Key Difference from RCA-Specific Plan:**
- Generic metadata (arbitrary key-value pairs)
- Generic database schema (JSONB for flexibility)
- Module named `agent_tracer` (not `rca_system.trace`)
- Zero domain-specific terminology

---

## Changes from Original Plan

### ❌ Remove:
- Hardcoded `job_id`, `build_number`, `test_suite` fields
- RCA-specific table columns
- Module path `rca_system.trace`

### ✅ Add:
- Generic `metadata: Dict[str, Any]`
- JSONB columns in PostgreSQL for flexible metadata
- Module path `agent_tracer` (standalone library)
- Example usage for multiple agent types (not just RCA)

---

## Prerequisites

**Required:**
- Python 3.11+ installed
- PostgreSQL 14+ running locally or accessible
- pip/venv for dependency management

**Environment Setup:**
```bash
# Create generic agent_tracer library
mkdir -p agent_tracer/{core,storage,tests}
cd agent_tracer

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install pytest pytest-cov psycopg2-binary pydantic python-dateutil
```

---

## Task 1: Core Trace Data Models (Generic)

**Files:**
- Create: `agent_tracer/__init__.py`
- Create: `agent_tracer/core/__init__.py`
- Create: `agent_tracer/core/schemas.py`
- Create: `tests/core/test_schemas.py`

### Step 1: Write failing test for generic Trace schema

Create `tests/__init__.py` (empty)
Create `tests/core/__init__.py` (empty)

Create `tests/core/test_schemas.py`:
```python
import pytest
from datetime import datetime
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
        metadata={"custom_field": "custom_value"}  # ← Generic dict, not typed!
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
        type="api_request",  # ← Not limited to "manual" or "webhook"
        source="external_system",
        triggered_by="api_client_xyz"
    )

    assert trigger.type == "api_request"
    assert trigger.source == "external_system"
```

### Step 2: Run test to verify it fails

Run: `pytest tests/core/test_schemas.py::test_trace_creation_minimal -v`

Expected: FAIL with "ModuleNotFoundError: No module named 'agent_tracer.core.schemas'"

### Step 3: Implement generic Trace data models

Create `agent_tracer/__init__.py`:
```python
"""Agent Tracer - Generic tracing library for AI agent systems."""

__version__ = "0.1.0"

from agent_tracer.core.schemas import Trace, Span, Step, Artifact, TriggerInfo
from agent_tracer.core.trace_client import TraceClient

__all__ = [
    "Trace",
    "Span",
    "Step",
    "Artifact",
    "TriggerInfo",
    "TraceClient"
]
```

Create `agent_tracer/core/__init__.py` (empty)

Create `agent_tracer/core/schemas.py`:
```python
"""Generic Agent Tracer data models - works with any agent system."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
import uuid


class TriggerInfo(BaseModel):
    """Generic trigger information - works for any agent system"""
    type: str  # ← Generic: "manual", "webhook", "alert", "schedule", "api_request", etc.
    source: str  # ← Generic: "user", "jenkins", "prometheus", "github", "api", etc.
    triggered_by: str  # Email, system name, or identifier
    triggered_at: datetime = Field(default_factory=datetime.utcnow)


class TraceSummary(BaseModel):
    """Summary metrics for completed trace"""
    total_spans: int = 0
    failed_spans: int = 0

    # Optional fields - agent system can add custom metrics
    custom_metrics: Dict[str, Any] = Field(default_factory=dict)


class Trace(BaseModel):
    """
    Top-level trace representing agent system execution.

    Generic design: Works with any agent system (RCA, monitoring, CI/CD, orchestration, etc.)
    """
    trace_id: str = Field(default_factory=lambda: f"trace_{uuid.uuid4()}")
    trace_type: str = "agent_execution"  # ← Generic default, can be customized
    status: str = "running"  # ← Generic: any status string allowed

    created_at: datetime = Field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None

    trigger: TriggerInfo

    # ✅ GENERIC: Arbitrary metadata dictionary
    metadata: Dict[str, Any] = Field(default_factory=dict)

    root_span_id: Optional[str] = None
    spans: List[Any] = Field(default_factory=list)

    summary: TraceSummary = Field(default_factory=TraceSummary)

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class AgentMetadata(BaseModel):
    """Agent-specific metadata for spans"""
    agent_type: str
    timeout_limit_ms: Optional[int] = None
    retry_count: int = 0

    # ✅ GENERIC: Additional custom fields
    custom_fields: Dict[str, Any] = Field(default_factory=dict)


class StorageInfo(BaseModel):
    """Storage information for artifacts"""
    strategy: str  # "inline" or "external_ref"
    location: Optional[str] = None
    size_bytes: int
    checksum: Optional[str] = None


class Artifact(BaseModel):
    """Artifact attached to span or step"""
    artifact_id: str = Field(default_factory=lambda: f"artifact_{uuid.uuid4().hex[:12]}")
    trace_id: str
    span_id: str
    step_id: Optional[str] = None

    name: str
    artifact_type: str  # ← Generic: any string allowed ("log", "metric", "report", etc.)
    content_type: str = "text/plain"

    storage: StorageInfo
    content: Optional[Any] = None
    preview: Optional[str] = None

    metadata: Dict[str, Any] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=datetime.utcnow)


class Step(BaseModel):
    """Action within a span"""
    step_id: str = Field(default_factory=lambda: f"step_{uuid.uuid4().hex[:12]}")
    span_id: str
    step_type: str  # ← Generic: any string allowed

    name: str
    status: str = "completed"  # ← Generic: any status string

    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None
    duration_ms: Optional[int] = None

    input: Dict[str, Any] = Field(default_factory=dict)
    output: Dict[str, Any] = Field(default_factory=dict)

    decision_logic: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, str]] = None


class Span(BaseModel):
    """Agent or phase execution span"""
    span_id: str = Field(default_factory=lambda: f"span_{uuid.uuid4().hex[:12]}")
    parent_span_id: Optional[str] = None
    trace_id: str

    name: str
    type: str  # ← Generic: any string allowed
    status: str = "running"  # ← Generic: any status string

    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None
    duration_ms: Optional[int] = None

    agent_metadata: Optional[AgentMetadata] = None

    steps: List[Step] = Field(default_factory=list)
    artifacts: List[Artifact] = Field(default_factory=list)

    output: Dict[str, Any] = Field(default_factory=dict)


Trace.model_rebuild()
```

### Step 4: Run tests to verify they pass

Run: `pytest tests/core/test_schemas.py -v`

Expected: 3 PASSED

### Step 5: Commit

```bash
git add agent_tracer/ tests/
git commit -m "feat: add generic Agent Tracer data models (works with any agent system)"
```

---

## Task 2: Generic Database Schema

**Files:**
- Create: `agent_tracer/storage/schema.sql`

### Step 1: Create generic SQL schema

Create `agent_tracer/storage/__init__.py` (empty)

Create `agent_tracer/storage/schema.sql`:
```sql
-- Generic Agent Tracer database schema for PostgreSQL
-- Works with ANY agent system (RCA, monitoring, CI/CD, orchestration, etc.)

-- Traces table (generic)
CREATE TABLE IF NOT EXISTS agent_tracers (
    trace_id UUID PRIMARY KEY,
    trace_type VARCHAR(100) NOT NULL DEFAULT 'agent_execution',
    status VARCHAR(50) NOT NULL,

    -- Generic trigger info
    trigger_type VARCHAR(100) NOT NULL,
    trigger_source VARCHAR(100),
    triggered_by VARCHAR(255),
    triggered_at TIMESTAMP NOT NULL,

    -- Timing
    created_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    duration_ms INTEGER,

    -- ✅ GENERIC: All agent-specific metadata stored as JSONB
    metadata JSONB NOT NULL DEFAULT '{}',

    -- Summary metrics
    total_spans INTEGER,
    failed_spans INTEGER,
    summary_metrics JSONB DEFAULT '{}',  -- ← Custom metrics per agent system

    -- Reference to full trace
    trace_document_url TEXT
);

-- Generic indexes
CREATE INDEX IF NOT EXISTS idx_traces_created_at ON agent_tracers(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_traces_trigger ON agent_tracers(triggered_by, trigger_type);
CREATE INDEX IF NOT EXISTS idx_traces_status ON agent_tracers(status);

-- ✅ JSONB indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_traces_metadata ON agent_tracers USING GIN(metadata);

-- Spans table (generic)
CREATE TABLE IF NOT EXISTS agent_spans (
    span_id VARCHAR(255) PRIMARY KEY,
    trace_id UUID NOT NULL REFERENCES agent_tracers(trace_id) ON DELETE CASCADE,
    parent_span_id VARCHAR(255),

    name VARCHAR(255) NOT NULL,
    span_type VARCHAR(100),
    status VARCHAR(50),

    start_time TIMESTAMP,
    end_time TIMESTAMP,
    duration_ms INTEGER,

    -- ✅ GENERIC: Agent metadata as JSONB
    agent_metadata JSONB DEFAULT '{}',

    span_document_url TEXT
);

-- Generic span indexes
CREATE INDEX IF NOT EXISTS idx_spans_trace ON agent_spans(trace_id);
CREATE INDEX IF NOT EXISTS idx_spans_type ON agent_spans(span_type);
CREATE INDEX IF NOT EXISTS idx_spans_status ON agent_spans(status);
CREATE INDEX IF NOT EXISTS idx_spans_agent_metadata ON agent_spans USING GIN(agent_metadata);

-- Example queries for different agent systems:

-- RCA system query:
-- SELECT * FROM agent_tracers WHERE metadata->>'job_id' = 'auth-service';

-- Monitoring system query:
-- SELECT * FROM agent_tracers WHERE metadata->>'alert_name' = 'HighCPUUsage';

-- CI/CD system query:
-- SELECT * FROM agent_tracers WHERE metadata->>'repo' = 'myorg/myrepo';
```

### Step 2: Commit

```bash
git add agent_tracer/storage/schema.sql
git commit -m "feat: add generic database schema with JSONB for flexible metadata"
```

---

## Task 3: Generic TraceClient

**Files:**
- Create: `agent_tracer/core/trace_client.py`
- Create: `tests/core/test_trace_client.py`

### Step 1: Write failing test for generic TraceClient

Create `tests/core/test_trace_client.py`:
```python
import pytest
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
    assert client.current_trace["metadata"]["job_id"] == "auth-service-tests"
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

    assert client.current_trace["metadata"]["alert_name"] == "HighCPUUsage"
    assert client.current_trace["metadata"]["severity"] == "critical"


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

    assert client.current_trace["metadata"]["repo"] == "myorg/myrepo"
```

### Step 2: Run test to verify it fails

Run: `pytest tests/core/test_trace_client.py::test_start_trace_rca_use_case -v`

Expected: FAIL with "ModuleNotFoundError"

### Step 3: Implement generic TraceClient

Create `agent_tracer/core/trace_client.py`:
```python
"""Generic trace client - works with any agent system."""

import uuid
from datetime import datetime
from typing import Optional, Dict, Any
from contextlib import contextmanager

from .schemas import Trace, TriggerInfo, Span, Step, Artifact, StorageInfo


class TraceClient:
    """
    Generic trace client for agent systems.

    Works with any agent system: RCA, monitoring, CI/CD, orchestration, etc.
    """

    def __init__(self, storage_backend):
        """
        Initialize trace client

        Args:
            storage_backend: Storage backend implementing write_trace_metadata,
                           write_span, upload_artifact, finalize_trace
        """
        self.storage = storage_backend
        self.current_trace = None
        self.span_stack = []

    def start_trace(self, trigger_type: str, triggered_by: str,
                   metadata: Dict[str, Any], trace_type: str = "agent_execution") -> str:
        """
        Start a new trace (generic - works for any agent system)

        Args:
            trigger_type: Any string ("manual", "webhook", "alert", "schedule", etc.)
            triggered_by: Email, system name, or identifier
            metadata: Arbitrary dict with any keys (agent-system-specific)
            trace_type: Optional trace type (defaults to "agent_execution")

        Returns:
            trace_id: Unique identifier for this trace

        Examples:
            # RCA system
            client.start_trace("webhook", "jenkins", {
                "job_id": "test-job",
                "build_number": 123
            })

            # Monitoring system
            client.start_trace("alert", "prometheus", {
                "alert_name": "HighCPU",
                "severity": "critical"
            })

            # CI/CD system
            client.start_trace("commit", "github", {
                "repo": "org/repo",
                "commit_sha": "abc123"
            })
        """
        trace_id = f"trace_{uuid.uuid4()}"

        trigger_info = TriggerInfo(
            type=trigger_type,
            source=triggered_by,  # Can be "user", "jenkins", "prometheus", etc.
            triggered_by=triggered_by
        )

        trace = Trace(
            trace_id=trace_id,
            trace_type=trace_type,
            trigger=trigger_info,
            metadata=metadata  # ✅ Generic dict - no validation!
        )

        self.current_trace = trace.model_dump()
        self.storage.write_trace_metadata(trace_id, self.current_trace)

        return trace_id

    @contextmanager
    def span(self, name: str, span_type: str, agent_metadata: Optional[Dict] = None):
        """
        Context manager for creating spans (generic)

        Args:
            name: Human-readable span name
            span_type: Any string ("agent", "phase", "task", "workflow", etc.)
            agent_metadata: Optional agent-specific metadata dict

        Yields:
            span: Span dictionary (mutable)
        """
        span_id = f"span_{uuid.uuid4().hex[:12]}"
        parent_span_id = self.span_stack[-1]["span_id"] if self.span_stack else None

        span_data = {
            "span_id": span_id,
            "parent_span_id": parent_span_id,
            "trace_id": self.current_trace["trace_id"],
            "name": name,
            "type": span_type,
            "status": "running",
            "start_time": datetime.utcnow().isoformat(),
            "agent_metadata": agent_metadata or {},
            "steps": [],
            "artifacts": [],
            "output": {}
        }

        self.span_stack.append(span_data)

        try:
            yield span_data
            span_data["status"] = "completed"
        except Exception as e:
            span_data["status"] = "failed"
            span_data["error"] = {
                "message": str(e),
                "type": type(e).__name__
            }
            raise
        finally:
            span_data["end_time"] = datetime.utcnow().isoformat()
            span_data["duration_ms"] = self._calculate_duration(
                datetime.fromisoformat(span_data["start_time"]),
                datetime.fromisoformat(span_data["end_time"])
            )

            self.current_trace["spans"].append(span_data)
            self.span_stack.pop()
            self.storage.write_span(self.current_trace["trace_id"], span_data)

    def add_step(self, name: str, step_type: str, input_data: Dict, output_data: Dict) -> Dict:
        """Add a step to current span (generic)"""
        if not self.span_stack:
            raise ValueError("No active span - use span() context manager first")

        step_data = {
            "step_id": f"step_{uuid.uuid4().hex[:12]}",
            "span_id": self.span_stack[-1]["span_id"],
            "step_type": step_type,
            "name": name,
            "status": "completed",
            "start_time": datetime.utcnow().isoformat(),
            "input": input_data,
            "output": output_data
        }

        self.span_stack[-1]["steps"].append(step_data)
        return step_data

    def add_artifact(self, name: str, artifact_type: str, content: Any,
                    metadata: Optional[Dict] = None) -> str:
        """Add artifact to current span (generic)"""
        if not self.span_stack:
            raise ValueError("No active span")

        import json

        artifact_id = f"artifact_{uuid.uuid4().hex[:12]}"
        content_str = json.dumps(content) if isinstance(content, (dict, list)) else str(content)
        size_bytes = len(content_str.encode('utf-8'))

        artifact_data = {
            "artifact_id": artifact_id,
            "trace_id": self.current_trace["trace_id"],
            "span_id": self.span_stack[-1]["span_id"],
            "name": name,
            "artifact_type": artifact_type,
            "content_type": "application/json" if isinstance(content, (dict, list)) else "text/plain",
            "metadata": metadata or {},
            "created_at": datetime.utcnow().isoformat()
        }

        if size_bytes < 10_000:
            artifact_data["storage"] = {"strategy": "inline", "size_bytes": size_bytes}
            artifact_data["content"] = content
        else:
            location = self.storage.upload_artifact(
                self.current_trace["trace_id"],
                artifact_id,
                content_str
            )
            artifact_data["storage"] = {
                "strategy": "external_ref",
                "location": location,
                "size_bytes": size_bytes
            }
            artifact_data["content"] = None
            artifact_data["preview"] = content_str[:500]

        self.span_stack[-1]["artifacts"].append(artifact_data)
        return artifact_id

    def add_decision(self, name: str, reasoning: str, criteria: list, final_score: float) -> Dict:
        """Add decision point with reasoning (generic)"""
        return self.add_step(
            name=name,
            step_type="decision",
            input_data={"criteria": criteria},
            output_data={
                "reasoning": reasoning,
                "criteria": criteria,
                "final_score": final_score,
                "decision_logic": {
                    "reasoning": reasoning,
                    "criteria": criteria,
                    "final_score": final_score
                }
            }
        )

    def complete_trace(self, status: str, summary: Dict[str, Any]) -> str:
        """Complete the trace (generic)"""
        self.current_trace["status"] = status
        self.current_trace["completed_at"] = datetime.utcnow().isoformat()
        self.current_trace["duration_ms"] = self._calculate_duration(
            datetime.fromisoformat(self.current_trace["created_at"]),
            datetime.fromisoformat(self.current_trace["completed_at"])
        )

        self.current_trace["summary"].update(summary)
        self.current_trace["summary"]["total_spans"] = len(self.current_trace["spans"])
        self.current_trace["summary"]["failed_spans"] = sum(
            1 for s in self.current_trace["spans"]
            if s["status"] in ["failed", "timeout"]
        )

        self.storage.finalize_trace(
            self.current_trace["trace_id"],
            self.current_trace
        )

        return self.current_trace["trace_id"]

    def _calculate_duration(self, start: datetime, end: datetime) -> int:
        """Calculate duration in milliseconds"""
        return int((end - start).total_seconds() * 1000)
```

### Step 4: Run tests to verify they pass

Run: `pytest tests/core/test_trace_client.py -v`

Expected: 3 PASSED (one for each use case)

### Step 5: Commit

```bash
git add agent_tracer/core/trace_client.py tests/core/test_trace_client.py
git commit -m "feat: implement generic TraceClient (works with RCA, monitoring, CI/CD, etc.)"
```

---

## Task 4: Update Storage Backend for Generic Schema

**Files:**
- Create: `agent_tracer/storage/storage_backend.py`
- Create: `tests/storage/test_storage_backend.py`

### Step 1: Write tests for generic storage

Create `tests/storage/__init__.py` (empty)

Create `tests/storage/test_storage_backend.py`:
```python
import pytest
import json
import tempfile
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
        "trigger": {"type": "webhook", "source": "jenkins", "triggered_by": "jenkins-bot"},
        "metadata": {"job_id": "test-job", "build_number": 123},  # ← RCA-specific
        "created_at": "2026-02-07T10:00:00"
    }

    backend.write_trace_metadata("trace_test123", trace)

    cursor = mock_db.cursor.return_value
    cursor.execute.assert_called_once()

    # Verify JSONB metadata storage
    sql = cursor.execute.call_args[0][0]
    assert "INSERT INTO agent_tracers" in sql
    assert "metadata" in sql  # JSONB column


def test_write_trace_metadata_monitoring(mock_db, temp_storage_dir):
    """Test writing monitoring trace metadata"""
    backend = TraceStorageBackend(mock_db, temp_storage_dir)

    trace = {
        "trace_id": "trace_monitor",
        "trigger": {"type": "alert", "source": "prometheus", "triggered_by": "alertmanager"},
        "metadata": {"alert_name": "HighCPU", "severity": "critical"},  # ← Monitoring-specific
        "created_at": "2026-02-07T10:00:00"
    }

    backend.write_trace_metadata("trace_monitor", trace)

    # Verify it works with different metadata structure
    cursor = mock_db.cursor.return_value
    cursor.execute.assert_called_once()
```

### Step 2: Implement generic storage backend

Create `agent_tracer/storage/storage_backend.py`:
```python
"""Generic storage backend for Agent Tracer."""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any


class TraceStorageBackend:
    """Generic storage backend using PostgreSQL + disk storage"""

    def __init__(self, db_conn, storage_dir: str):
        self.db = db_conn
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)

    def write_trace_metadata(self, trace_id: str, trace: Dict[str, Any]):
        """Write trace metadata to PostgreSQL (generic schema)"""
        cursor = self.db.cursor()

        cursor.execute("""
            INSERT INTO agent_tracers (
                trace_id, trace_type, status, trigger_type, trigger_source,
                triggered_by, triggered_at, created_at, metadata
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
        """, (
            trace_id,
            trace.get("trace_type", "agent_execution"),
            trace.get("status", "running"),
            trace["trigger"]["type"],
            trace["trigger"]["source"],
            trace["trigger"]["triggered_by"],
            trace["trigger"]["triggered_at"],
            trace["created_at"],
            json.dumps(trace["metadata"])  # ← Store as JSONB (any structure!)
        ))

        self.db.commit()

    def write_span(self, trace_id: str, span: Dict[str, Any]):
        """Write span to PostgreSQL"""
        cursor = self.db.cursor()

        cursor.execute("""
            INSERT INTO agent_spans (
                span_id, trace_id, parent_span_id, name, span_type,
                status, start_time, end_time, duration_ms, agent_metadata
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
        """, (
            span["span_id"],
            trace_id,
            span.get("parent_span_id"),
            span["name"],
            span["type"],
            span["status"],
            span["start_time"],
            span.get("end_time"),
            span.get("duration_ms"),
            json.dumps(span.get("agent_metadata", {}))  # ← JSONB
        ))

        self.db.commit()

    def upload_artifact(self, trace_id: str, artifact_id: str, content: str) -> str:
        """Upload artifact to disk storage"""
        trace_dir = self.storage_dir / trace_id / "artifacts"
        trace_dir.mkdir(parents=True, exist_ok=True)

        artifact_path = trace_dir / f"{artifact_id}.txt"
        with open(artifact_path, 'w', encoding='utf-8') as f:
            f.write(content)

        return f"file://{artifact_path}"

    def finalize_trace(self, trace_id: str, trace: Dict[str, Any]):
        """Finalize trace"""
        cursor = self.db.cursor()

        cursor.execute("""
            UPDATE agent_tracers SET
                status = %s,
                completed_at = %s,
                duration_ms = %s,
                total_spans = %s,
                failed_spans = %s,
                summary_metrics = %s::jsonb,
                trace_document_url = %s
            WHERE trace_id = %s
        """, (
            trace["status"],
            trace["completed_at"],
            trace["duration_ms"],
            trace["summary"]["total_spans"],
            trace["summary"]["failed_spans"],
            json.dumps(trace["summary"].get("custom_metrics", {})),  # ← JSONB
            f"file://{self.storage_dir}/{trace_id}/trace.json",
            trace_id
        ))

        self.db.commit()

        # Write complete trace JSON
        trace_dir = self.storage_dir / trace_id
        trace_dir.mkdir(parents=True, exist_ok=True)

        trace_file = trace_dir / "trace.json"
        with open(trace_file, 'w', encoding='utf-8') as f:
            json.dump(trace, f, indent=2)

    def get_trace_full(self, trace_id: str) -> Dict[str, Any]:
        """Retrieve complete trace"""
        trace_file = self.storage_dir / trace_id / "trace.json"

        if not trace_file.exists():
            return None

        with open(trace_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    def query_traces_by_metadata(self, metadata_key: str, metadata_value: Any) -> list:
        """
        Query traces by metadata field (works with any agent system)

        Examples:
            # RCA system
            backend.query_traces_by_metadata("job_id", "auth-service")

            # Monitoring system
            backend.query_traces_by_metadata("alert_name", "HighCPU")

            # CI/CD system
            backend.query_traces_by_metadata("repo", "myorg/myrepo")
        """
        cursor = self.db.cursor()

        cursor.execute("""
            SELECT trace_id, metadata, created_at
            FROM agent_tracers
            WHERE metadata->>%s = %s
            ORDER BY created_at DESC
            LIMIT 100
        """, (metadata_key, str(metadata_value)))

        rows = cursor.fetchall()
        return [
            {"trace_id": row[0], "metadata": row[1], "created_at": row[2]}
            for row in rows
        ]
```

### Step 3: Run tests

Run: `pytest tests/storage/test_storage_backend.py -v`

Expected: 2 PASSED

### Step 4: Commit

```bash
git add agent_tracer/storage/storage_backend.py tests/storage/test_storage_backend.py
git commit -m "feat: implement generic storage backend with JSONB support"
```

---

## Task 5: Documentation for Generic Library

**Files:**
- Create: `README.md`
- Create: `docs/QUICKSTART.md`
- Create: `docs/USE_CASES.md`

### Step 1: Write library README

Create `README.md`:
```markdown
# Agent Tracer - Generic Tracing Library

**Universal tracing library for ANY AI agent system** - RCA, monitoring, CI/CD, orchestration, or custom agents.

## Features

✅ **100% Generic** - Zero domain-specific coupling
✅ **Flexible Metadata** - Any key-value pairs, stored as JSONB
✅ **Hierarchical Tracing** - Trace → Spans → Steps → Artifacts
✅ **Decision Capture** - Reasoning, criteria, confidence scores
✅ **Multi-Use Cases** - Works with RCA, monitoring, CI/CD, and more

## Quick Start

```python
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend
import psycopg2

# Setup
db_conn = psycopg2.connect(...)
storage = TraceStorageBackend(db_conn, "/path/to/storage")
client = TraceClient(storage)

# Start trace (with YOUR metadata structure)
trace_id = client.start_trace(
    trigger_type="webhook",  # or "alert", "commit", "schedule", etc.
    triggered_by="your-system",
    metadata={
        # ✅ Any fields you want!
        "your_field_1": "value1",
        "your_field_2": 123,
        "nested": {"data": "works too"}
    }
)

# Create spans and capture decisions
with client.span("My Agent", "agent"):
    client.add_decision(
        name="Make Decision",
        reasoning="Your reasoning here",
        criteria=[{"factor": "score", "score": 0.9, "weight": 1.0}],
        final_score=0.9
    )

# Complete
client.complete_trace(status="completed", summary={})
```

## Use Cases

### 1. RCA System
```python
client.start_trace("webhook", "jenkins", {
    "job_id": "auth-service-tests",
    "build_number": 456,
    "test_suite": "integration"
})
```

### 2. Monitoring System
```python
client.start_trace("alert", "prometheus", {
    "alert_name": "HighCPUUsage",
    "severity": "critical",
    "instance": "prod-server-03"
})
```

### 3. CI/CD System
```python
client.start_trace("commit", "github", {
    "repo": "myorg/myrepo",
    "commit_sha": "abc123",
    "branch": "main"
})
```

### 4. Custom Agent System
```python
client.start_trace("user_request", "api", {
    "request_id": "req_xyz",
    "endpoint": "/api/process",
    "user_id": "user123"
})
```

## Installation

```bash
pip install psycopg2-binary pydantic python-dateutil

# Setup database
python scripts/setup_database.py localhost agent_tracer_db postgres password
```

## Documentation

- [Quickstart Guide](docs/QUICKSTART.md)
- [Use Cases](docs/USE_CASES.md)
- [API Reference](docs/API.md)

## License

MIT
```

### Step 2: Write use cases guide

Create `docs/USE_CASES.md`:
```markdown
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
```

### Step 3: Commit

```bash
git add README.md docs/
git commit -m "docs: add generic library documentation with multiple use cases"
```

---

## Summary

**✓ Generic Library Complete!**

**What Changed:**
- ❌ Removed: Hardcoded RCA-specific fields (`job_id`, `build_number`, etc.)
- ✅ Added: Generic `metadata: Dict[str, Any]` (JSONB in PostgreSQL)
- ✅ Renamed: `rca_system.trace` → `agent_tracer` (standalone library)
- ✅ Examples: Multiple use cases (RCA, monitoring, CI/CD, custom)

**Works With:**
- ✅ RCA systems
- ✅ Monitoring/alerting systems
- ✅ CI/CD pipelines
- ✅ Custom orchestration systems
- ✅ **Any future agent system you build!**

**Zero Coupling:**
- No domain-specific terminology
- No hardcoded fields
- No assumptions about agent types
- Pure, reusable library

---

## RCA Integration

To use with your RCA system:

```python
from agent_tracer import TraceClient

# Just pass RCA-specific metadata as dict
trace_id = client.start_trace(
    trigger_type="manual",
    triggered_by="sre@example.com",
    metadata={
        "job_id": "auth-service-tests",  # ← RCA-specific
        "build_number": 123,              # ← RCA-specific
        "test_suite": "integration"       # ← RCA-specific
    }
)
```

The library doesn't know or care about these fields - they're just data!

---

**This plan is now 100% generic and reusable. Ready to implement?**
