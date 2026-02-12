# ADR-001: Custom Tracing Implementation Over OpenTelemetry

**Status**: Accepted
**Date**: 2026-02-09
**Deciders**: Engineering Team
**Related Issues**: [Fix Report](../plans/fix-agent-trace-generic-library.md)

---

## Context

We built a generic agent tracing library to provide observability for AI agent workflows, specifically designed to support Root Cause Analysis (RCA) agents and other agent systems. The library captures execution traces with hierarchical spans, agent decisions with reasoning, and artifacts.

During code review, we identified that OpenTelemetry (OTel) provides similar tracing capabilities with mature infrastructure, including:
- Native Trace/Span primitives with automatic timing
- GenAI semantic conventions for AI agent observability
- Thread-safe context propagation
- Built-in exporters (Jaeger, Tempo, Prometheus)
- Rich ecosystem and tooling

This raised the question: **Should we adopt OTel or continue with our custom implementation?**

---

## Decision

**We will keep the custom tracing implementation** and fix the identified issues (naming collision, thread safety, deprecated APIs, schema design, storage backend, test coverage) rather than migrating to OpenTelemetry.

---

## Rationale

### 1. Implementation Status: Already Built and Working

**Current State:**
- ✅ Core library implemented (schemas, trace client, storage backend)
- ✅ 21 tests passing (100% success rate)
- ✅ 5 complete examples (Ollama agent, multiple scenarios, trace viewer, query interface)
- ✅ Comprehensive documentation (README, quickstart, use cases)
- ✅ Demonstrated end-to-end with real agent scenarios

**Cost of Migration:**
- Requires 2-3 weeks of architectural redesign
- Must rewrite all 21 tests to use OTel APIs
- All 5 examples need migration to OTel patterns
- Documentation needs complete rewrite
- Risk of introducing new bugs during migration

**Verdict:** The custom implementation works. Migration is a complete rewrite, not an enhancement.

---

### 2. Simplicity and User Experience

**Custom Implementation Benefits:**
- **Zero dependencies**: Only Pydantic + psycopg2, no OTel setup
- **Clear abstractions**: `Trace`, `Span`, `Step`, `Artifact` map directly to agent concepts
- **Simple API**: `trace_client.start_trace()`, `with trace_client.span()`, `add_decision()`
- **No configuration overhead**: No exporters, processors, samplers to configure
- **Lightweight**: Small package, fast installation

**OTel Complexity:**
- Must configure tracer provider, exporters, processors
- Users need to understand OTel concepts (Context, TracerProvider, SpanProcessor)
- Requires OTel collector or backend setup for visualization
- 4-5 additional package dependencies
- Learning curve for team and users

**Verdict:** Our API is simpler and more intuitive for agent-specific use cases.

---

### 3. Domain-Specific Features

**Our library includes agent-specific concepts that OTel doesn't natively support:**

| Feature | Our Implementation | OTel Equivalent | Gap |
|---------|-------------------|-----------------|-----|
| **Decision Capture** | `add_decision()` with reasoning, criteria, weighted scores | Span events | OTel has no semantic conventions for agent reasoning |
| **Artifact Storage** | Inline (<10KB) vs external (disk/S3) with preview | Span attributes (limited size) | OTel spans can't store large blobs efficiently |
| **JSONB Metadata Queries** | `query_traces_by_metadata("job_id", "auth-service")` | Custom exporter required | OTel exporters don't provide query APIs |
| **Agent Workflow Phases** | Natural hierarchy: Trace → Phase Spans → Agent Spans → Steps | Requires custom span types | No semantic conventions for agent phases |
| **Completion Summary** | Auto-calculated metrics: failed spans, custom metrics | Custom aggregation logic | OTel doesn't aggregate span data |

**If we adopted OTel:**
- Still need custom code for decisions, artifacts, JSONB queries, summaries
- End up with "OTel + custom extensions" instead of unified library
- Added complexity of maintaining both OTel integration and custom features

**Verdict:** OTel solves the wrong problem. We need agent-specific observability, not general distributed tracing.

---

### 4. Deployment and Infrastructure

**Custom Implementation:**
- PostgreSQL for metadata (already required for RCA agent data)
- Local file system for artifacts (or S3 with simple boto3 integration)
- Simple trace viewer script (works immediately)
- No additional infrastructure

**OTel Requirements:**
- OTel Collector (separate service to run)
- Jaeger/Tempo backend (database + UI service)
- Prometheus for metrics (optional but common)
- Network configuration for exporters
- Container orchestration for collector deployment

**Example OTel Setup Complexity:**
```yaml
# Need to configure and deploy:
- OTel Collector (YAML config, 100+ lines)
- Jaeger backend (database, query service, UI)
- Network policies for exporter endpoints
- Authentication/authorization for collector
```

**Verdict:** OTel requires significant additional infrastructure that doesn't add value for our use case.

---

### 5. Stability and Risk

**OTel Concerns:**
- **GenAI semantic conventions**: Still in "Development" status (not Stable)
- **Breaking changes**: Conventions can change, requiring code updates
- **Dependency churn**: OTel releases frequently, must track compatibility
- **Abstraction coupling**: Locked into OTel's API design decisions

**Custom Implementation:**
- **Full control**: Can modify any behavior without upstream approval
- **Stable API**: We define the contract and guarantee stability
- **Minimal dependencies**: Pydantic (stable 2.x) and psycopg2 (mature)
- **Risk isolation**: Bugs are ours to fix, not waiting for upstream

**Verdict:** Custom implementation offers more stability and control for our specific needs.

---

### 6. Time to Value

**Fix Current Implementation:**
- 1-2 weeks to fix all identified issues (#1, #3-8)
- Incremental improvements, ship fixes progressively
- Users get improved library quickly

**Adopt OTel:**
- 2-3 weeks for complete architectural migration
- Big-bang rewrite with higher risk
- No incremental value until migration complete

**Verdict:** Fixing the current implementation delivers value faster.

---

## Consequences

### Positive

✅ **Fast to Ship**: Fix issues in 1-2 weeks vs 2-3 weeks for OTel migration
✅ **Simple User Experience**: No OTel concepts, clean agent-focused API
✅ **Full Control**: Own every line, modify anything for agent use cases
✅ **Minimal Dependencies**: Lightweight package, easy installation
✅ **Domain-Optimized**: Built specifically for agent observability, not general tracing
✅ **Low Infrastructure**: Only needs PostgreSQL (already required)
✅ **Stable API**: No upstream breaking changes from OTel

### Negative

⚠️ **Manual Thread Safety**: Must implement `contextvars` for concurrent agents (Issue #3)
⚠️ **No Distributed Tracing**: Can't propagate traces across HTTP/RPC without custom code
⚠️ **Limited Visualization**: Trace viewer script only, no Jaeger/Grafana integration
⚠️ **No Async Support**: Must build `AsyncTraceClient` separately (Issue #9a)
⚠️ **Maintenance Burden**: All bugs and features are our responsibility
⚠️ **Ecosystem Gap**: Can't leverage OTel tools or APM integrations

### Accepted Trade-offs

We accept these limitations because:
1. **Thread safety** is fixable with `contextvars` (medium effort, one-time fix)
2. **Distributed tracing** is not needed for single-agent RCA workflows
3. **Trace viewer** is sufficient for debugging; Jaeger is overkill for our scale
4. **Async support** can be added post-MVP if needed (Issue #9a is P3-Low)
5. **Maintenance** is manageable for a focused agent observability library
6. **Ecosystem tools** are designed for microservices, not agent workflows

---

## When to Reconsider OTel

We should revisit this decision if:

1. **Multi-service agent systems**: Agents call external services and need distributed trace propagation
2. **Enterprise APM requirements**: Must integrate with Datadog, New Relic, or similar
3. **Scale requirements**: >1000 concurrent agents requiring industrial-strength observability
4. **GenAI conventions stabilize**: OTel's GenAI semantic conventions reach "Stable" status
5. **Team expertise**: Team gains deep OTel experience and can maintain integration
6. **Infrastructure exists**: Organization already runs OTel collectors and backends

---

## Implementation Plan

### Phase 1: Critical Fixes (Week 1)

**Priority 0-1 Issues:**
1. **Naming Collision** (P0): Rename library to avoid Cursor's Agent Tracer spec
   - Options: `agent_tracerr`, `agent_observe`, `agentic_trace`, `agent_telemetry`
   - Update module name, imports, database tables, documentation
2. **Thread Safety** (P1): Implement `contextvars` for concurrent agent support
   - Replace `self.current_trace` and `self.span_stack` with context variables
   - Add thread safety tests

### Phase 2: Code Quality Fixes (Week 1-2)

**Priority 2 Issues:**
3. **Deprecated API** (P2): Replace `datetime.utcnow()` with `datetime.now(timezone.utc)`
4. **Eager Import** (P2): Fix `__init__.py` to avoid importing non-existent modules
5. **Schema Design** (P2): Fix `List[Any]` typing, consistent naming, Pydantic V2 style
6. **Storage Backend** (P2): Fix datetime serialization, missing keys, portable paths, error handling
7. **Test Coverage** (P2): Add ~20 tests for comprehensive coverage

### Phase 3: Documentation (Week 2)

8. **Update Documentation**: Reflect naming changes, document thread safety, add architecture notes
9. **Migration Guide**: If renaming library, provide migration guide for existing users

---

## References

- [Fix Report: Agent Tracer Generic Library](../plans/fix-agent-trace-generic-library.md)
- [OpenTelemetry GenAI Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/gen-ai/)
- [OpenTelemetry Python SDK](https://opentelemetry.io/docs/instrumentation/python/)
- [Pydantic V2 Documentation](https://docs.pydantic.dev/latest/)

---

## Signatures

**Decision Maker**: Engineering Team
**Date**: 2026-02-09
**Review Date**: 2026-08-09 (6 months)
