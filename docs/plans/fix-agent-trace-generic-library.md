# Fix Report: Agent Tracer Generic Library

**Date**: 2026-02-09
**Reviewed Document**: [2026-02-07-agent-trace-generic-library.md](./2026-02-07-agent-trace-generic-library.md)
**Status**: Review Complete -- Fixes Required Before Implementation

---

## Summary

The generic library plan is a meaningful improvement over the original RCA-specific design.
The move to `Dict[str, Any]` metadata, JSONB in PostgreSQL, and multi-use-case examples
are all correct decisions. However, 9 categories of issues were identified that must be
addressed before implementation. Issues range from a critical naming collision to missing
thread safety, deprecated APIs, and incomplete test coverage.

### Priority Overview

| #   | Section                       | Priority      | Impact |
| --- | ----------------------------- | ------------- | ------ |
| 1   | Naming Collision              | P0 - Critical | High   |
| 2   | Missing OTel Integration      | P1 - High     | High   |
| 3   | Thread Safety                 | P1 - High     | High   |
| 4   | Deprecated API Usage          | P2 - Medium   | Medium |
| 5   | Eager Import in `__init__.py` | P2 - Medium   | Medium |
| 6   | Schema Design Issues          | P2 - Medium   | Medium |
| 7   | Storage Backend Issues        | P2 - Medium   | Medium |
| 8   | Test Coverage Gaps            | P2 - Medium   | Medium |
| 9   | Missing Features              | P3 - Low      | Low    |

---

## Section 1: Naming Collision

**Priority**: P0 - Critical
**Impact**: High
**Affected**: All files, module name, README, docs, imports

### Description

The library is named "Agent Tracer" (`agent_tracer` module). This name directly collides
with Cursor's open specification called "Agent Tracer" (https://agent-trace.dev/,
https://github.com/cursor/agent-trace).

These are two completely different things:

- **Cursor's Agent Tracer**: An open standard for tracking AI code attribution --
  which AI model wrote which lines of code. Data model: Files -> Conversations -> Ranges.
- **This library**: An agent workflow observability/tracing library --
  tracking execution spans, decisions, and artifacts. Data model: Traces -> Spans -> Steps -> Artifacts.

Anyone who discovers this library and searches for "Agent Tracer" will find the wrong
specification. Contributors and consumers will be confused by the mismatch.

### Affected Code

- Module directory: `agent_tracer/` (plan lines 46, 62-65)
- Package init: `agent_tracer/__init__.py` (plan lines 160-177)
- All `from agent_tracer...` imports in test files (plan lines 76, 447, 791)
- README title and all documentation (plan lines 1028-1133)
- Database table names: `agent_tracers`, `agent_spans` (plan lines 352, 389)

### Fix

Rename the library. Suggested alternatives:

- `agent_tracerr` -- emphasizes it is a tracer, not the Agent Tracer spec
- `agent_observe` -- highlights the observability purpose
- `agentic_trace` -- avoids exact name collision while keeping discoverability
- `agent_telemetry` -- aligns with the OTel ecosystem language

The rename affects:

1. Module directory name
2. All Python imports
3. Database table name prefix
4. README, docs, and all markdown references
5. pip package name (if published)

---

## Section 2: Missing OTel Integration

**Priority**: P1 - High
**Impact**: High
**Affected**: `agent_tracer/core/schemas.py`, `agent_tracer/core/trace_client.py`, `agent_tracer/storage/`

### Description

The plan builds custom implementations of concepts that OpenTelemetry already provides:

- Custom `Trace` and `Span` models (OTel has native Trace/Span)
- Custom span nesting via `self.span_stack` (OTel has `Context` propagation)
- Custom duration calculation via `_calculate_duration` (OTel handles this automatically)
- Custom storage backend (OTel has exporters for Jaeger, Tempo, PostgreSQL, etc.)

OTel now has GenAI semantic conventions (Development status) that are purpose-built for
AI agent observability:

| This Library's Concept   | OTel Equivalent                                           |
| ------------------------ | --------------------------------------------------------- |
| `Trace`                  | OTel `Trace` (stable)                                     |
| `Span` (agent execution) | OTel `Span` with `gen_ai.agent.*` attributes              |
| `Step` (tool_call)       | `Span` with `gen_ai.operation.name = execute_tool`        |
| `Step` (llm_call)        | `Span` with `gen_ai.operation.name = chat`                |
| Agent identity           | `gen_ai.agent.id`, `gen_ai.agent.name`                    |
| Agent invocation         | `invoke_agent` span operation                             |
| LLM token tracking       | `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` |
| LLM model info           | `gen_ai.request.model`, `gen_ai.response.model`           |
| Duration calculation     | Automatic via OTel SDK                                    |
| Span nesting             | `Context` propagation (thread-safe)                       |
| Export to Jaeger/Tempo   | Built-in OTel exporters                                   |
| Prometheus metrics       | OTel Metrics -> Prometheus exporter                       |

### What OTel does NOT cover (still needs custom code)

- `decision_logic` (reasoning, criteria, weighted scores) -- RCA-domain-specific
- `Artifact` storage (inline vs external blobs) -- OTel spans have attributes, not large attachments
- JSONB metadata querying in PostgreSQL -- needs a custom OTel exporter
- `complete_trace` summary logic -- custom aggregation
- Dual-audience views (SRE vs Developer) -- presentation layer

### Affected Code

- `agent_tracer/core/schemas.py` (plan lines 182-320): Replace `Trace`, `Span`, `Step` with OTel equivalents
- `agent_tracer/core/trace_client.py` (plan lines 516-758): Replace with OTel-based client
- `agent_tracer/storage/storage_backend.py` (plan lines 850-1000): Replace with OTel exporter + custom artifact storage

### Fix

Recommended architecture:

```
Layer 1: OTel Python SDK (traces, spans, metrics)
  -- GenAI semantic conventions (agent, LLM, tool spans)
  -- Custom attributes (decision_logic, confidence, artifacts)

Layer 2: OTel Exporters
  -- OTLP -> Jaeger/Tempo (span visualization, timeline)
  -- Prometheus (metrics)
  -- Custom exporter -> PostgreSQL (metadata for JSONB querying)
  -- Custom exporter -> disk/S3 (large artifacts)

Layer 3: Presentation
  -- Grafana/Jaeger (Developer View -- free)
  -- Custom SRE View (thin API layer over PostgreSQL)
```

Add to `requirements.txt`:

```
opentelemetry-api
opentelemetry-sdk
opentelemetry-exporter-otlp
opentelemetry-exporter-prometheus
```

Keep custom additions as OTel span attributes (e.g., `rca.decision.reasoning`) and
span events (e.g., artifact references).

---

## Section 3: Thread Safety

**Priority**: P1 - High
**Impact**: High
**Affected**: `agent_tracer/core/trace_client.py` (Task 3)

### Description

The `TraceClient` class stores mutable state at the instance level:

```python
# Plan lines 534-544 (trace_client.py)
class TraceClient:
    def __init__(self, storage_backend):
        self.storage = storage_backend
        self.current_trace = None   # <-- shared mutable state
        self.span_stack = []        # <-- shared mutable state
```

If two RCA investigations (or any agents) run concurrently in threads or async tasks
and share a `TraceClient` instance, they will corrupt each other's trace and span data.

The `span` context manager reads and writes `self.span_stack` (plan lines 613, 629, 649)
and `self.current_trace` (plan lines 618, 648) without any synchronization.

### Affected Code

- `TraceClient.__init__` (plan line 534): `self.current_trace` and `self.span_stack`
- `TraceClient.span` (plan lines 599-650): reads/writes shared state
- `TraceClient.add_step` (plan lines 652-669): reads `self.span_stack`
- `TraceClient.add_artifact` (plan lines 671-712): reads `self.span_stack`
- `TraceClient.complete_trace` (plan lines 732-753): reads/writes `self.current_trace`

### Fix

Option A (if keeping custom implementation):

```python
import contextvars

_current_trace: contextvars.ContextVar = contextvars.ContextVar('current_trace', default=None)
_span_stack: contextvars.ContextVar = contextvars.ContextVar('span_stack', default=None)
```

This makes each thread/async task get its own trace context automatically.

Option B (recommended): Adopt OTel, which handles context propagation natively via
`opentelemetry.context` and is both thread-safe and async-safe.

---

## Section 4: Deprecated API Usage

**Priority**: P2 - Medium
**Impact**: Medium
**Affected**: `agent_tracer/core/schemas.py` (Task 1), `agent_tracer/core/trace_client.py` (Task 3)

### Description

`datetime.utcnow()` is deprecated since Python 3.12 (see Python docs and PEP 587).
The plan targets Python 3.11+ but should be forward-compatible. The function returns
a naive datetime (no timezone info), which can cause subtle bugs when comparing
timestamps or serializing to ISO 8601.

### Affected Code

All `datetime.utcnow` calls in the plan:

**schemas.py:**
- `TriggerInfo.triggered_at` default factory (plan line 196)
- `Trace.created_at` default factory (plan line 218)
- `Artifact.created_at` default factory (plan line 274)
- `Step.start_time` default factory (plan line 286)
- `Span.start_time` default factory (plan line 307)

**trace_client.py:**
- `span` context manager start_time (plan line 622)
- `span` context manager end_time (plan line 642)
- `add_step` start_time (plan line 663)
- `add_artifact` created_at (plan line 691)
- `complete_trace` completed_at (plan line 735)

Total: 10 occurrences across 2 files.

### Fix

Replace all occurrences:

```python
# Before (deprecated)
from datetime import datetime
datetime.utcnow()

# After (correct)
from datetime import datetime, timezone
datetime.now(timezone.utc)
```

For Pydantic default factories:

```python
# Before
triggered_at: datetime = Field(default_factory=datetime.utcnow)

# After
triggered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
```

---

## Section 5: Eager Import in `__init__.py`

**Priority**: P2 - Medium
**Impact**: Medium
**Affected**: `agent_tracer/__init__.py` (Task 1)

### Description

The `__init__.py` created in Task 1 eagerly imports `TraceClient`:

```python
# Plan lines 166-167 (agent_tracer/__init__.py)
from agent_tracer.core.schemas import Trace, Span, Step, Artifact, TriggerInfo
from agent_tracer.core.trace_client import TraceClient  # <-- does not exist yet in Task 1
```

`TraceClient` is not created until Task 3. This means after Task 1 is complete,
running `import agent_tracer` or `from agent_tracer.core.schemas import Trace` will
fail with `ModuleNotFoundError: No module named 'agent_tracer.core.trace_client'`.

This breaks the TDD workflow: after implementing Task 1, the tests cannot even import
the schemas because the package-level `__init__.py` tries to import a file that does
not yet exist.

### Affected Code

- `agent_tracer/__init__.py` (plan lines 160-177)

### Fix

Option A -- Incremental `__init__.py`: Only import schemas in Task 1, add `TraceClient`
import in Task 3 when the file exists.

Option B -- Lazy imports:

```python
def __getattr__(name):
    if name == "TraceClient":
        from agent_tracer.core.trace_client import TraceClient
        return TraceClient
    raise AttributeError(f"module 'agent_tracer' has no attribute {name}")
```

Option A is simpler and recommended.

---

## Section 6: Schema Design Issues

**Priority**: P2 - Medium
**Impact**: Medium
**Affected**: `agent_tracer/core/schemas.py` (Task 1)

### Description

**Issue 6a: `Trace.spans` typed as `List[Any]`**

```python
# Plan line 228 (schemas.py)
spans: List[Any] = Field(default_factory=list)
```

And the resulting workaround:

```python
# Plan line 319 (schemas.py)
Trace.model_rebuild()
```

Using `List[Any]` defeats the purpose of Pydantic validation. Any data -- strings,
integers, random dicts -- can be appended to `spans` without type checking.
The `model_rebuild()` call is a hack to resolve forward references that should not
be needed if classes are ordered correctly.

**Issue 6b: `TraceSummary.custom_metrics` naming**

```python
# Plan line 205 (schemas.py)
custom_metrics: Dict[str, Any] = Field(default_factory=dict)
```

The field is named `custom_metrics` in `TraceSummary` but the pattern elsewhere in the
codebase is `metadata` (on `Trace`, `Artifact`) or `custom_fields` (on `AgentMetadata`).
Three different names for the same concept (arbitrary key-value dict) reduces consistency.

**Issue 6c: Pydantic V2 `Config` class**

```python
# Plan lines 232-235 (schemas.py)
class Config:
    json_encoders = {
        datetime: lambda v: v.isoformat()
    }
```

In Pydantic V2, `class Config` is deprecated in favor of `model_config = ConfigDict(...)`.
Also, `json_encoders` is deprecated; the recommended approach is custom serializers.

### Affected Code

- `Trace` class definition (plan lines 208-235)
- `TraceSummary` class definition (plan lines 199-205)
- `Trace.model_rebuild()` call (plan line 319)

### Fix

**6a**: Reorder class definitions so `Span` is defined before `Trace`:

```python
# Define in this order: TriggerInfo -> TraceSummary -> StorageInfo ->
# AgentMetadata -> Step -> Artifact -> Span -> Trace
class Span(BaseModel):
    ...

class Trace(BaseModel):
    spans: List[Span] = Field(default_factory=list)
    # No model_rebuild() needed
```

**6b**: Pick one consistent name. Recommend `extra` or `metadata` across all models.

**6c**: Use Pydantic V2 style:

```python
from pydantic import ConfigDict

class Trace(BaseModel):
    model_config = ConfigDict(ser_json_timedelta='iso8601')
```

---

## Section 7: Storage Backend Issues

**Priority**: P2 - Medium
**Impact**: Medium
**Affected**: `agent_tracer/storage/storage_backend.py` (Task 4)

### Description

**Issue 7a: `triggered_at` serialization**

```python
# Plan line 884 (storage_backend.py)
trace["trigger"]["triggered_at"],
```

When `TraceClient.start_trace` calls `trace.model_dump()`, the `triggered_at` field
may be serialized as an ISO string or may remain a `datetime` object depending on the
Pydantic serialization mode. The SQL INSERT expects a specific format. No explicit
conversion is performed.

**Issue 7b: Missing `triggered_at` key handling**

The test data in `test_write_trace_metadata_rca` (plan lines 811-815) does not include
a `triggered_at` key in the trigger dict:

```python
"trigger": {"type": "webhook", "source": "jenkins", "triggered_by": "jenkins-bot"},
```

But the SQL on plan line 884 directly accesses `trace["trigger"]["triggered_at"]`,
which will raise a `KeyError`.

**Issue 7c: Non-portable `file://` URIs**

```python
# Plan line 924 (storage_backend.py)
return f"file://{artifact_path}"
```

`file://` URIs with absolute paths are machine-specific. If the storage directory
is `/Users/dev1/traces/`, the URI will not work on any other machine. The same issue
appears in `finalize_trace` (plan line 947).

**Issue 7d: `get_trace_full` returns `None` for missing traces**

```python
# Plan lines 965-966 (storage_backend.py)
if not trace_file.exists():
    return None
```

Returning `None` for a missing trace is ambiguous (caller cannot distinguish "trace
not found" from "trace has no data"). Other methods do not follow this pattern --
they let exceptions propagate.

**Issue 7e: `query_traces_by_metadata` string coercion**

```python
# Plan line 993 (storage_backend.py)
cursor.execute("""...""", (metadata_key, str(metadata_value)))
```

Calling `str()` on the value converts integers and booleans to strings. This breaks
JSONB queries for numeric values (e.g., `metadata->>'build_number' = '123'` works,
but `metadata->>'threshold_exceeded' = '95.0'` may not match `95.0` stored as a number
in JSONB).

### Fix

- **7a**: Explicitly serialize datetime: `trace["trigger"]["triggered_at"].isoformat()` if datetime, else pass as-is.
- **7b**: Add `"triggered_at": "2026-02-07T10:00:00Z"` to test data, or handle missing key with `.get()`.
- **7c**: Store relative paths instead of `file://` URIs. Use `str(artifact_path.relative_to(self.storage_dir))`.
- **7d**: Raise a `TraceNotFoundError` (custom exception) instead of returning `None`.
- **7e**: Use JSONB containment operator instead of text extraction:
  ```sql
  WHERE metadata @> %s::jsonb
  ```
  With `json.dumps({metadata_key: metadata_value})` as the parameter. This handles
  all JSON types correctly.

---

## Section 8: Test Coverage Gaps

**Priority**: P2 - Medium
**Impact**: Medium
**Affected**: `tests/core/test_schemas.py`, `tests/core/test_trace_client.py`, `tests/storage/test_storage_backend.py`

### Description

The plan includes the following test counts:

- `test_schemas.py`: 3 tests (trace creation, arbitrary metadata, generic trigger)
- `test_trace_client.py`: 3 tests (start_trace for RCA, monitoring, CI/CD)
- `test_storage_backend.py`: 2 tests (write metadata for RCA, monitoring)

**Total: 8 tests.** This is insufficient for a library intended for production use.

### Missing Test Cases

**TraceClient tests (missing):**

| Test Case                         | Method             | Why It Matters                                                                |
| --------------------------------- | ------------------ | ----------------------------------------------------------------------------- |
| Span nesting (parent-child)       | `span()`           | Core feature -- verifies `parent_span_id` is set correctly for nested spans   |
| `add_step` outside a span         | `add_step()`       | Should raise `ValueError` -- error path untested                              |
| `add_artifact` outside a span     | `add_artifact()`   | Should raise `ValueError` -- error path untested                              |
| `add_artifact` with content >10KB | `add_artifact()`   | Exercises the external storage path (`upload_artifact` call)                  |
| `add_decision`                    | `add_decision()`   | Method has zero test coverage                                                 |
| `complete_trace`                  | `complete_trace()` | Summary calculation, failed span counting, duration -- all untested           |
| Span error handling               | `span()`           | The `except` branch (plan lines 634-640) sets `status = "failed"` -- untested |
| Span duration calculation         | `span()`           | `_calculate_duration` is never tested directly or indirectly                  |

**Storage backend tests (missing):**

| Test Case                        | Method                       | Why It Matters                       |
| -------------------------------- | ---------------------------- | ------------------------------------ |
| `write_span`                     | `write_span()`               | Zero test coverage                   |
| `upload_artifact`                | `upload_artifact()`          | Zero test coverage                   |
| `finalize_trace`                 | `finalize_trace()`           | Zero test coverage                   |
| `get_trace_full` (success)       | `get_trace_full()`           | Zero test coverage                   |
| `get_trace_full` (missing trace) | `get_trace_full()`           | Boundary condition -- returns `None` |
| `query_traces_by_metadata`       | `query_traces_by_metadata()` | Zero test coverage                   |

**Schema tests (missing):**

| Test Case                | Model         | Why It Matters                                       |
| ------------------------ | ------------- | ---------------------------------------------------- |
| `Span` creation          | `Span`        | No test verifies Span model works                    |
| `Step` creation          | `Step`        | No test verifies Step model works                    |
| `Artifact` creation      | `Artifact`    | No test verifies Artifact model works                |
| `StorageInfo` creation   | `StorageInfo` | No test verifies StorageInfo model works             |
| Serialization round-trip | All models    | No test verifies `model_dump()` / `model_validate()` |

### Fix

Add at minimum these test categories to reach adequate coverage:

1. **Span nesting test**: Create nested spans, verify `parent_span_id` chain
2. **Error path tests**: Verify `ValueError` when calling `add_step`/`add_artifact` with no active span
3. **Large artifact test**: Pass content >10KB, verify `upload_artifact` is called on storage backend
4. **`add_decision` test**: Verify output structure matches expected format
5. **`complete_trace` test**: Verify summary fields are computed correctly
6. **Span failure test**: Raise an exception inside `with client.span(...)`, verify status is "failed"
7. **All storage methods**: At least one test per public method
8. **All schema models**: At least one creation test per model class

Estimated additional tests needed: ~20.

---

## Section 9: Missing Features

**Priority**: P3 - Low
**Impact**: Low
**Affected**: Overall architecture

### Description

These are not bugs but capabilities that a production-grade agent tracing library
would typically need. They should be tracked as future work items.

**9a: No async support**

The `span()` method is a synchronous context manager (`@contextmanager`). Agent systems
built with `asyncio` cannot use `async with client.span(...)`. This requires an
`@asynccontextmanager` variant.

**9b: No trace/span ID correlation with external systems**

There is no mechanism to propagate trace IDs via HTTP headers (W3C Trace Context) or
message queues. If agents call external services, the trace chain breaks.

**9c: No retry/timeout tracking on spans**

The `AgentMetadata` schema has `retry_count` and `timeout_limit_ms` fields (plan
lines 241-242), but the `TraceClient.span()` method does not track or enforce these.
There is no automatic timeout detection or retry counting.

**9d: No log integration**

No mechanism to inject `trace_id` and `span_id` into Python's standard `logging`
module. Structured logging with trace context is essential for correlating logs with
traces.

**9e: No configuration mechanism**

The artifact size threshold is hardcoded to 10,000 bytes (plan line 694):

```python
if size_bytes < 10_000:
```

There is no configuration file, environment variable, or constructor parameter to
customize this or other settings (storage directory, database connection, etc.).

### Fix

Track as backlog items for post-MVP:

1. Add `AsyncTraceClient` with `@asynccontextmanager` spans
2. Add W3C Trace Context propagation helpers
3. Add automatic timeout detection in `span()` based on `timeout_limit_ms`
4. Add a `TraceLogHandler` or log filter that injects trace/span IDs
5. Add a `TraceConfig` dataclass for all tunable parameters

---

## Full Issue Summary

| #   | Issue                                                                   | Priority | Impact | Task      | Fix Complexity     |
| --- | ----------------------------------------------------------------------- | -------- | ------ | --------- | ------------------ |
| 1   | Library name collides with Cursor's Agent Tracer spec                    | P0       | High   | All       | Low (rename)       |
| 2   | Builds custom tracing from scratch instead of using OTel                | P1       | High   | All       | High (redesign)    |
| 3   | `TraceClient` is not thread-safe                                        | P1       | High   | Task 3    | Medium             |
| 4   | `datetime.utcnow()` deprecated in Python 3.12+                          | P2       | Medium | Task 1, 3 | Low (find/replace) |
| 5   | `__init__.py` imports `TraceClient` before it exists                    | P2       | Medium | Task 1    | Low                |
| 6a  | `Trace.spans` typed as `List[Any]` + `model_rebuild()` hack             | P2       | Medium | Task 1    | Low (reorder)      |
| 6b  | Inconsistent naming (`custom_metrics` vs `metadata` vs `custom_fields`) | P2       | Medium | Task 1    | Low                |
| 6c  | Pydantic V1-style `class Config` (deprecated in V2)                     | P2       | Medium | Task 1    | Low                |
| 7a  | `triggered_at` datetime serialization not handled                       | P2       | Medium | Task 4    | Low                |
| 7b  | Test data missing `triggered_at` key                                    | P2       | Medium | Task 4    | Low                |
| 7c  | Non-portable `file://` URIs for artifacts                               | P2       | Medium | Task 4    | Low                |
| 7d  | `get_trace_full` returns `None` instead of raising                      | P2       | Medium | Task 4    | Low                |
| 7e  | `query_traces_by_metadata` breaks on non-string values                  | P2       | Medium | Task 4    | Low                |
| 8   | Only 8 tests total; ~20 additional tests needed                         | P2       | Medium | All       | Medium             |
| 9a  | No async support                                                        | P3       | Low    | Task 3    | Medium             |
| 9b  | No W3C Trace Context propagation                                        | P3       | Low    | Future    | Medium             |
| 9c  | No automatic timeout/retry tracking                                     | P3       | Low    | Future    | Low                |
| 9d  | No structured log integration                                           | P3       | Low    | Future    | Low                |
| 9e  | Hardcoded configuration (10KB threshold, etc.)                          | P3       | Low    | Task 3, 4 | Low                |

---

## Recommended Action Order

1. **Decide on OTel** (Section 2) -- This decision changes the entire implementation.
   If adopting OTel, Sections 3, 4, and parts of 6-7 become moot because OTel handles
   traces, spans, context propagation, and duration natively.

2. **Rename the library** (Section 1) -- Do this before writing any code to avoid
   rework.

3. **Fix `__init__.py`** (Section 5) -- Needed for the TDD workflow to function at all.

4. **Fix schemas** (Section 6) -- Reorder classes, fix typing, update to Pydantic V2 style.

5. **Fix deprecated APIs** (Section 4) -- Simple find/replace across 2 files.

6. **Fix storage backend** (Section 7) -- Address all 5 sub-issues.

7. **Add missing tests** (Section 8) -- Write the ~20 additional test cases.

8. **Track future features** (Section 9) -- Add to backlog, do not block MVP.
