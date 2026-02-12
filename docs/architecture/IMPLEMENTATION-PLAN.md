# Implementation Plan: Fix Agent Tracer Library Issues

**Date**: 2026-02-09
**Status**: Ready to Execute
**Related Documents**:
- [ADR-001: Custom Tracing Over OpenTelemetry](./ADR-001-custom-tracing-over-opentelemetry.md)
- [Fix Report](../plans/fix-agent-trace-generic-library.md)

---

## Overview

This plan addresses all P0-P2 priority issues identified in the fix report. P3 issues (async support, W3C context, etc.) are tracked as future enhancements.

**Total Issues**: 9 categories, 15 specific fixes
**Estimated Time**: 1-2 weeks
**Complexity**: Medium (surgical fixes, no architecture change)

---

## Phase 1: Critical Naming Fix (Day 1)

### Issue #1: Naming Collision with Cursor's Agent Tracer

**Priority**: P0 - Critical
**Impact**: High (brand confusion, SEO conflict)
**Effort**: Low (find/replace across codebase)

#### Problem

The library name "Agent Tracer" (`agent_tracer` module) collides with Cursor's open specification called "Agent Tracer" (https://agent-trace.dev/). These are completely different systems:

- **Cursor's Agent Tracer**: AI code attribution tracking (which AI wrote which code)
- **Our Library**: Agent workflow observability (execution traces, decisions, artifacts)

#### Proposed Solution

**New Library Name**: `agent_tracerr`

**Rationale:**
- Emphasizes it's a tracer, not the Agent Tracer spec
- Clear differentiation from Cursor's specification
- SEO-friendly and discoverable
- Maintains "agent" keyword for agent observability context

**Alternative Names Considered:**
- `agent_observe` - Too generic, weak branding
- `agentic_trace` - Awkward phrasing
- `agent_telemetry` - Implies metrics, not traces

#### Changes Required

1. **Module Directory**
   ```bash
   mv agent_tracer/ agent_tracerr/
   ```

2. **Python Imports** (8 files)
   - `agent_tracerr/__init__.py`
   - `agent_tracerr/core/schemas.py`
   - `agent_tracerr/core/trace_client.py`
   - `agent_tracerr/storage/storage_backend.py`
   - All test files (3 files)
   - All example files (5 files)

   **Find/Replace**: `from agent_tracer` → `from agent_tracerr`

3. **Database Table Names** (1 file)
   - `agent_tracerr/storage/schema.sql`

   **Changes**:
   ```sql
   -- Before
   CREATE TABLE agent_tracers (...);
   CREATE TABLE agent_spans (...);

   -- After
   CREATE TABLE agent_tracerr_traces (...);
   CREATE TABLE agent_tracerr_spans (...);
   ```

4. **Documentation** (4 files)
   - `README.md`
   - `docs/QUICKSTART.md`
   - `docs/USE_CASES.md`
   - `examples/README.md`

   **Find/Replace**: "Agent Tracer" → "Agent Tracerr"

5. **Package Metadata** (if publishing to PyPI)
   - `setup.py` or `pyproject.toml`
   - Package name: `agent-tracer`

#### Validation

- [ ] All imports resolve correctly
- [ ] All tests pass after rename
- [ ] Documentation references updated
- [ ] Database schema updated
- [ ] Examples run successfully

---

## Phase 2: Thread Safety Fix (Days 2-3)

### Issue #3: TraceClient Not Thread-Safe

**Priority**: P1 - High
**Impact**: High (data corruption in concurrent agents)
**Effort**: Medium (requires contextvars implementation)

#### Problem

`TraceClient` stores mutable state at instance level:
```python
class TraceClient:
    def __init__(self, storage_backend):
        self.current_trace = None   # Shared across threads!
        self.span_stack = []        # Shared across threads!
```

If two agents run concurrently, they corrupt each other's traces.

#### Solution: Use Context Variables

**File**: `agent_tracerr/core/trace_client.py`

```python
import contextvars
from datetime import datetime, timezone
from typing import Optional, Dict, Any, List

# Context variables for thread-safe storage
_current_trace: contextvars.ContextVar = contextvars.ContextVar(
    'current_trace',
    default=None
)
_span_stack: contextvars.ContextVar = contextvars.ContextVar(
    'span_stack',
    default=None
)

class TraceClient:
    def __init__(self, storage_backend):
        self.storage = storage_backend
        # Remove: self.current_trace = None
        # Remove: self.span_stack = []

    def start_trace(self, ...):
        trace = Trace(...)
        _current_trace.set(trace)  # Thread-safe!
        _span_stack.set([])        # Thread-safe!
        return trace.trace_id

    @contextmanager
    def span(self, name: str, span_type: str):
        current_trace = _current_trace.get()
        if not current_trace:
            raise ValueError("No active trace")

        span_stack = _span_stack.get()
        if span_stack is None:
            span_stack = []
            _span_stack.set(span_stack)

        # ... rest of span logic using context variables
```

#### Changes Required

1. **Add contextvars imports**
   ```python
   import contextvars
   ```

2. **Replace instance variables with context variables**
   - `self.current_trace` → `_current_trace.get()` / `_current_trace.set(...)`
   - `self.span_stack` → `_span_stack.get()` / `_span_stack.set(...)`

3. **Update all methods**
   - `start_trace()` (2 occurrences)
   - `span()` (5 occurrences)
   - `add_step()` (2 occurrences)
   - `add_artifact()` (2 occurrences)
   - `add_decision()` (2 occurrences)
   - `complete_trace()` (2 occurrences)

#### Validation Tests

**New Test File**: `tests/core/test_trace_client_thread_safety.py`

```python
import threading
import pytest
from agent_tracerr import TraceClient

def test_concurrent_traces_isolated():
    """Verify two threads don't corrupt each other's traces"""
    storage = MockStorage()
    client = TraceClient(storage)

    results = []

    def run_agent(agent_id: str):
        trace_id = client.start_trace(
            trigger_type="concurrent_test",
            triggered_by=agent_id,
            metadata={"agent_id": agent_id}
        )
        with client.span(f"Agent {agent_id} Work", "agent"):
            client.add_step(f"Step from {agent_id}", "action", {}, {})
        client.complete_trace("completed", {})
        results.append((agent_id, trace_id))

    # Run two agents concurrently
    thread1 = threading.Thread(target=run_agent, args=("agent_1",))
    thread2 = threading.Thread(target=run_agent, args=("agent_2",))

    thread1.start()
    thread2.start()
    thread1.join()
    thread2.join()

    # Verify both traces completed successfully
    assert len(results) == 2
    assert results[0][0] != results[1][0]  # Different agents
    assert results[0][1] != results[1][1]  # Different trace IDs
```

---

## Phase 3: Deprecated API and Schema Fixes (Days 4-5)

### Issue #4: Deprecated datetime.utcnow()

**Priority**: P2 - Medium
**Impact**: Medium (forward compatibility)
**Effort**: Low (find/replace)

#### Changes

**Files to Update** (2 files, 10 occurrences):
- `agent_tracerr/core/schemas.py` (5 occurrences)
- `agent_tracerr/core/trace_client.py` (5 occurrences)

**Find/Replace**:
```python
# Before (deprecated)
from datetime import datetime
datetime.utcnow()

# After (correct)
from datetime import datetime, timezone
datetime.now(timezone.utc)
```

**For Pydantic default factories**:
```python
# Before
triggered_at: datetime = Field(default_factory=datetime.utcnow)

# After
triggered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

---

### Issue #5: Eager Import in __init__.py

**Priority**: P2 - Medium
**Impact**: Medium (breaks TDD workflow)
**Effort**: Low

#### Problem

`agent_tracerr/__init__.py` imports `TraceClient` before it exists (created in Task 3).

#### Solution

**File**: `agent_tracerr/__init__.py`

```python
"""
Agent Tracerr - Generic agent workflow observability library
"""

__version__ = "0.1.0"

# Import schemas (available after Task 1)
from agent_tracerr.core.schemas import (
    Trace,
    Span,
    Step,
    Artifact,
    TriggerInfo,
    TraceSummary,
    StorageInfo,
    AgentMetadata,
)

# Import trace client (conditional import for incremental development)
try:
    from agent_tracerr.core.trace_client import TraceClient
except ImportError:
    # TraceClient not yet implemented
    TraceClient = None

# Import storage backend (conditional import)
try:
    from agent_tracerr.storage.storage_backend import TraceStorageBackend
except ImportError:
    TraceStorageBackend = None

__all__ = [
    "TraceClient",
    "TraceStorageBackend",
    "Trace",
    "Span",
    "Step",
    "Artifact",
    "TriggerInfo",
    "TraceSummary",
    "StorageInfo",
    "AgentMetadata",
]
```

---

### Issue #6: Schema Design Fixes

**Priority**: P2 - Medium
**Impact**: Medium (type safety, consistency)
**Effort**: Low

#### Issue 6a: Trace.spans typed as List[Any]

**File**: `agent_tracerr/core/schemas.py`

**Solution**: Reorder class definitions so `Span` is defined before `Trace`

```python
# Define in this order:
# 1. TriggerInfo
# 2. TraceSummary
# 3. StorageInfo
# 4. AgentMetadata
# 5. Step
# 6. Artifact
# 7. Span (before Trace!)
# 8. Trace

class Span(BaseModel):
    span_id: str = Field(default_factory=lambda: f"span_{uuid.uuid4().hex[:12]}")
    # ... rest of Span definition

class Trace(BaseModel):
    trace_id: str = Field(default_factory=lambda: f"trace_{uuid.uuid4().hex[:12]}")
    spans: List[Span] = Field(default_factory=list)  # Now properly typed!
    # ... rest of Trace definition

# Remove: Trace.model_rebuild()  # No longer needed!
```

#### Issue 6b: Inconsistent naming (custom_metrics vs metadata)

**File**: `agent_tracerr/core/schemas.py`

**Solution**: Standardize on `extra` for all flexible dictionaries

```python
class TraceSummary(BaseModel):
    total_spans: int = 0
    failed_spans: int = 0
    extra: Dict[str, Any] = Field(default_factory=dict)  # Was: custom_metrics

class Artifact(BaseModel):
    artifact_id: str = Field(...)
    name: str
    artifact_type: str
    metadata: Dict[str, Any] = Field(default_factory=dict)  # Keep as metadata (domain-specific)
    # ...

class AgentMetadata(BaseModel):
    agent_id: str
    agent_type: str
    extra: Dict[str, Any] = Field(default_factory=dict)  # Was: custom_fields
```

**Rationale**:
- `metadata` for domain-specific data (artifacts, traces)
- `extra` for arbitrary user extensions (summaries, agent metadata)

#### Issue 6c: Pydantic V1 Config class

**File**: `agent_tracerr/core/schemas.py`

**Solution**: Use Pydantic V2 ConfigDict

```python
from pydantic import BaseModel, Field, ConfigDict

class Trace(BaseModel):
    model_config = ConfigDict(
        json_encoders={
            datetime: lambda v: v.isoformat()
        }
    )
    # ... rest of Trace definition
```

---

## Phase 4: Storage Backend Fixes (Days 6-7)

### Issue #7: Storage Backend Issues

**Priority**: P2 - Medium
**Impact**: Medium (correctness, portability)
**Effort**: Low

**File**: `agent_tracerr/storage/storage_backend.py`

#### Issue 7a: triggered_at serialization

```python
# Before (line 884)
trace["trigger"]["triggered_at"],

# After
def _serialize_datetime(dt):
    """Convert datetime to ISO string if needed"""
    if isinstance(dt, datetime):
        return dt.isoformat()
    return dt

# In write_trace_metadata:
triggered_at = trace["trigger"].get("triggered_at")
triggered_at_str = _serialize_datetime(triggered_at) if triggered_at else None
```

#### Issue 7b: Missing triggered_at handling

```python
# Add to write_trace_metadata
triggered_at = trace["trigger"].get("triggered_at")
if not triggered_at:
    triggered_at = datetime.now(timezone.utc).isoformat()
```

#### Issue 7c: Non-portable file:// URIs

```python
# Before (line 924)
return f"file://{artifact_path}"

# After
relative_path = artifact_path.relative_to(self.storage_dir)
return str(relative_path)  # Store relative path, not absolute file:// URI
```

#### Issue 7d: get_trace_full returns None

```python
# Before (lines 965-966)
if not trace_file.exists():
    return None

# After
class TraceNotFoundError(Exception):
    """Raised when trace does not exist"""
    pass

# In get_trace_full:
if not trace_file.exists():
    raise TraceNotFoundError(f"Trace not found: {trace_id}")
```

#### Issue 7e: query_traces_by_metadata string coercion

```python
# Before (line 993)
cursor.execute("""...""", (metadata_key, str(metadata_value)))

# After - use JSONB containment
cursor.execute("""
    SELECT trace_id, metadata, created_at
    FROM agent_tracerr_traces
    WHERE metadata @> %s::jsonb
    ORDER BY created_at DESC
""", (json.dumps({metadata_key: metadata_value}),))
```

---

## Phase 5: Test Coverage (Days 8-10)

### Issue #8: Test Coverage Gaps

**Priority**: P2 - Medium
**Impact**: Medium (production readiness)
**Effort**: Medium (~20 new tests)

**Current**: 8 tests
**Target**: 28+ tests

#### New Tests Required

**File**: `tests/core/test_trace_client.py` (add 13 tests)

```python
def test_span_nesting_parent_child():
    """Verify parent_span_id is set correctly for nested spans"""

def test_add_step_outside_span_raises_error():
    """Should raise ValueError when no active span"""

def test_add_artifact_outside_span_raises_error():
    """Should raise ValueError when no active span"""

def test_add_artifact_large_content_uses_external_storage():
    """Content >10KB should call upload_artifact"""

def test_add_decision():
    """Verify decision_logic structure"""

def test_complete_trace_calculates_summary():
    """Verify total_spans, failed_spans, duration calculation"""

def test_span_error_handling_sets_status_failed():
    """Exception in span context should mark status='failed'"""

def test_span_duration_calculation():
    """Verify duration_ms is calculated correctly"""

def test_multiple_spans_sequential():
    """Multiple spans in sequence work correctly"""

def test_span_with_metadata():
    """Spans can have custom metadata"""

def test_add_step_captures_timing():
    """Steps should have start_time and duration_ms"""

def test_add_artifact_inline_storage():
    """Small artifacts stored inline"""

def test_complete_trace_with_custom_metrics():
    """Custom metrics passed to complete_trace"""
```

**File**: `tests/storage/test_storage_backend.py` (add 6 tests)

```python
def test_write_span():
    """Verify span is written to disk correctly"""

def test_upload_artifact():
    """Verify artifact upload to storage"""

def test_finalize_trace():
    """Verify trace finalization with summary"""

def test_get_trace_full_success():
    """Retrieve complete trace with all spans"""

def test_get_trace_full_missing_trace_raises():
    """Should raise TraceNotFoundError for missing trace"""

def test_query_traces_by_metadata_jsonb():
    """Query with numeric, boolean, and string values"""
```

**File**: `tests/core/test_schemas.py` (add 5 tests)

```python
def test_span_creation():
    """Verify Span model works"""

def test_step_creation():
    """Verify Step model works"""

def test_artifact_creation():
    """Verify Artifact model works"""

def test_storage_info_creation():
    """Verify StorageInfo model works"""

def test_serialization_round_trip():
    """Verify model_dump() and model_validate() work"""
```

---

## Validation Checklist

### After Each Phase

- [ ] All tests pass (`pytest tests/ -v`)
- [ ] No deprecation warnings
- [ ] Examples run successfully
- [ ] Documentation updated
- [ ] Git commit with descriptive message

### Final Validation (Day 10)

- [ ] All 28+ tests passing
- [ ] Thread safety verified with concurrent test
- [ ] All examples run without errors
- [ ] Documentation reflects all changes
- [ ] Code quality checks pass (lint, typecheck)
- [ ] Performance benchmarks stable

---

## Success Metrics

**Quality**:
- Test coverage: ≥90% (from current ~60%)
- Zero P0-P2 issues remaining
- All deprecation warnings resolved

**Performance**:
- No performance regression
- Thread-safe operations <1ms overhead

**Documentation**:
- ADR published
- All examples updated
- Migration guide (if library renamed)

---

## Rollout Plan

### Week 1: Implementation
- Days 1-3: P0-P1 issues (naming, thread safety)
- Days 4-7: P2 issues (deprecated APIs, schemas, storage)
- Days 8-10: Test coverage

### Week 2: Validation & Documentation
- Days 11-12: Integration testing with RCA Agent
- Days 13-14: Documentation updates, code review

---

## Risk Mitigation

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Breaking changes to API | Low | High | Maintain backward compatibility where possible |
| Test failures after fixes | Medium | Medium | Fix incrementally, validate after each phase |
| Performance regression | Low | Medium | Benchmark before/after, use contextvars efficiently |
| Documentation gaps | Medium | Low | Update docs alongside code changes |

---

## Future Enhancements (P3 Issues - Post-MVP)

Track in backlog, do not block MVP:

1. **Async support** (Issue #9a): Add `AsyncTraceClient` with `@asynccontextmanager`
2. **W3C Trace Context** (Issue #9b): Add distributed tracing headers
3. **Timeout/retry tracking** (Issue #9c): Automatic timeout detection in spans
4. **Log integration** (Issue #9d): Inject trace_id/span_id into logging
5. **Configuration** (Issue #9e): Add `TraceConfig` for tunable parameters

---

## References

- [Fix Report: Agent Tracer Generic Library](../plans/fix-agent-trace-generic-library.md)
- [ADR-001: Custom Tracing Over OpenTelemetry](./ADR-001-custom-tracing-over-opentelemetry.md)
- [Python contextvars Documentation](https://docs.python.org/3/library/contextvars.html)
- [Pydantic V2 Migration Guide](https://docs.pydantic.dev/latest/migration/)
