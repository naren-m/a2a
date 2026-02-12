# Agent Tracer Integration Design
**Date**: 2026-02-07
**Version**: 1.0
**Authors**: RCA System Team
**Status**: Design Review

---

## Executive Summary

This document outlines the integration of Agent Tracer protocol into the RCA (Root Cause Analysis) Agent system to provide comprehensive observability, debugging capabilities, and transparency for multi-agent workflows.

**Primary Goals**:
- **Debug Agent Behavior**: Understand why agents make specific decisions and take particular actions
- **End-to-End Observability**: Track complete RCA pipeline from Jenkins failure to report delivery
- **Dual-Audience Support**: Serve both developers (technical depth) and SREs (actionable insights)

**Implementation Approach**: Agent Tracer Protocol (purpose-built for AI agents)

**Timeline**: 8 weeks (MVP to production rollout)

---

## 1. System Overview

### 1.1 Current RCA Architecture

The RCA system consists of 5 phases:
1. **Trigger & Orchestration**: Jenkins failure triggers RCA Pipeline Manager
2. **Data Collection**: Parallel execution of Test Identifier, Jenkins Collector, K8s Agent
3. **Analysis**: Code Expert, Git Tracker, K8s Analysis, Memory Bank (with dependencies)
4. **Synthesis**: Report Generator (LLM-based)
5. **Delivery**: Webex, Dashboard, Storage

### 1.2 Agent Tracer Integration Points

Agent Tracer will instrument:
- **All 5 phases** with hierarchical spans
- **Agent execution** with decision reasoning capture
- **Tool calls** (API requests, database queries)
- **LLM interactions** (prompts, responses, costs)
- **Data flow** between agents via Investigation Context
- **Error handling** (timeouts, retries, fallbacks)

### 1.3 Design Principles

- **Minimal Performance Impact**: <5% overhead on RCA execution
- **Dual-Audience First**: Same trace data, different presentation layers
- **Progressive Enhancement**: Start with manual triggers (MVP), later we need to figure out how to handle webhooks
- **Storage Efficiency**: Inline for small data (<10KB), disk storage for large artifacts (need to figure out how to handle this)
- **Evidence-Based**: All decisions captured with reasoning and confidence scores

---

## 2. Agent Tracer Format & Schema

### 2.1 Hierarchy: Trace → Spans → Steps → Artifacts

**Trace** (Top-level): Complete RCA investigation from trigger to delivery
- Unique `trace_id` (maps to `rca_id`)
- Trigger information (manual vs webhook)
- Overall timing and status
- Summary metrics

**Span** (Agent/Phase Execution): Each agent or pipeline phase
- Parent-child relationships
- Agent metadata (type, timeout, dependencies)
- Status (completed, failed, timeout)
- Duration metrics

**Step** (Actions within Span): Granular operations
- Tool calls (API requests)
- LLM interactions
- Decision points (with reasoning)
- Data transformations

**Artifact** (Evidence): Attachments to spans/steps
- Console logs, metrics, reports
- LLM prompts/responses
- Decision calculations
- Storage: inline (<10KB) or external (S3)

### 2.2 Core Schemas

#### Trace Schema
```json
{
  "trace_id": "rca_{uuid}",
  "trace_type": "rca_investigation",
  "status": "completed|running|failed|partial",
  "created_at": "ISO8601",
  "completed_at": "ISO8601",
  "duration_ms": 165000,

  "trigger": {
    "type": "manual|webhook",
    "source": "user|jenkins_webhook",
    "triggered_by": "user@example.com",
    "triggered_at": "ISO8601"
  },

  "metadata": {
    "job_id": "microservice-a-unit-tests",
    "build_number": 1234,
    "failure_timestamp": "ISO8601",
    "test_suite": "unit",

    "manual_input": {
      "jenkins_url": "https://jenkins.example.com/job/...",
      "job_name": "microservice-a-unit-tests",
      "build_number": 1234,
      "user_notes": "Investigating flaky test failure"
    }
  },

  "root_span_id": "span_pipeline_manager",
  "spans": [...],

  "summary": {
    "total_spans": 15,
    "failed_spans": 1,
    "confidence_score": 0.82,
    "data_completeness": 0.95,
    "root_cause": "NullPointerException in UserService.authenticate()"
  }
}
```

#### Span Schema
```json
{
  "span_id": "span_{uuid}",
  "parent_span_id": "span_{parent_uuid}",
  "trace_id": "rca_{uuid}",

  "name": "Code Expert Agent",
  "type": "agent|phase|gate|delivery",
  "status": "completed|running|failed|timeout",

  "start_time": "ISO8601",
  "end_time": "ISO8601",
  "duration_ms": 37000,

  "agent_metadata": {
    "agent_type": "code_expert",
    "timeout_limit_ms": 60000,
    "retry_count": 0,
    "data_sources": ["investigation_context", "codebase_index"],
    "dependency_info": {
      "depends_on": "test_identifier",
      "wait_duration_ms": 3000,
      "reason": "Needs test metadata"
    }
  },

  "steps": [...],
  "artifacts": [...],

  "output": {
    "test_to_code_map": {...},
    "complexity_score": 0.73
  }
}
```

#### Step Schema
```json
{
  "step_id": "step_{uuid}",
  "span_id": "span_{uuid}",
  "step_type": "tool_call|llm_call|decision|transformation|gate",

  "name": "Query Jenkins API",
  "status": "completed|running|failed",

  "start_time": "ISO8601",
  "end_time": "ISO8601",
  "duration_ms": 3200,

  "input": {
    "tool": "jenkins_api",
    "method": "GET",
    "endpoint": "/job/microservice-a/1234/consoleText",
    "parameters": {...}
  },

  "output": {
    "status_code": 200,
    "bytes_retrieved": 45000,
    "artifact_ref": "artifact_console_logs_001"
  },

  "decision_logic": {
    "reasoning": "Commit modified auth logic 2h before failure",
    "criteria": [
      {"factor": "temporal_proximity", "score": 0.95, "weight": 0.4},
      {"factor": "code_area_match", "score": 0.85, "weight": 0.3}
    ],
    "final_score": 0.84
  },

  "error": null
}
```

#### Artifact Schema
```json
{
  "artifact_id": "artifact_{uuid}",
  "trace_id": "rca_{uuid}",
  "span_id": "span_{uuid}",
  "step_id": "step_{uuid}",

  "name": "Jenkins Console Logs",
  "artifact_type": "log|metric|report|evidence|prompt|response|graph|file",
  "content_type": "text/plain|application/json|image/png",

  "storage": {
    "strategy": "inline|external_ref",
    "location": "s3://rca-traces/artifacts/{artifact_id}.txt",
    "size_bytes": 45000,
    "checksum": "sha256:abc123..."
  },

  "content": "...",  // if inline, null if external
  "preview": "...\n[ERROR] NullPointerException at line 423\n...",

  "metadata": {
    "created_at": "ISO8601",
    "source": "jenkins_api",
    "encoding": "utf-8",
    "truncated": false,
    "retention_days": 90
  },

  "tags": ["jenkins", "console_logs", "error_detection"]
}
```

---

## 3. Instrumentation Points

### 3.1 Phase 1: Trigger & Orchestration

**Root Span**: "RCA Investigation"
- Capture: `job_id`, `build_number`, `failure_timestamp`, `trigger_type`
- **Step**: "Initialize Investigation Context" → Creates Redis state
- **Step**: "Spawn Data Collectors" → Logs which agents launched

### 3.2 Phase 2: Data Collection (Parallel)

**Parent Span**: "Data Collection Phase"

**Child Span 1**: "Test Identifier Agent"
- **Step**: "Query Jenkins API" (tool_call)
- **Step**: "Parse test results" (transformation)
- **Artifact**: Failed test list (evidence, inline)

**Child Span 2**: "Jenkins Data Collector"
- **Step**: "Fetch Jenkinsfile" (tool_call)
- **Step**: "Get console logs" (tool_call)
- **Artifact**: Console logs (log, external if >10KB)
- **Artifact**: Build parameters (evidence, inline)

**Child Span 3**: "Kubernetes Agent"
- **Step**: "Query pod logs" (tool_call)
- **Step**: "Fetch K8s events" (tool_call)
- **Step**: "Detect error patterns" (transformation)
- **Artifact**: Pod logs (log, external)
- **Artifact**: Resource metrics (metric, inline)

**Gate Step**: "Collection Complete"
- Records which collectors succeeded/timed out
- Calculates data completeness score

### 3.3 Phase 3: Analysis (Parallel with Dependencies)

**Parent Span**: "Analysis Phase"

**Child Span 1**: "Code Expert Agent"
- **Step**: "Map tests to code" (transformation)
- **Decision Step**: "Identify suspicious files"
  - Reasoning: "UserService.java directly referenced in stack trace"
  - Criteria: stack_trace_match (1.0, 0.6), test_name_match (0.9, 0.4)
  - Score: 0.96
- **Artifact**: Test-to-code mapping (evidence, inline)

**Child Span 2**: "Git Tracker Agent"
- **Dependency**: Waits for Code Expert (records wait duration)
- **Step**: "Query Git history" (tool_call)
- **Decision Step**: "Identify suspicious commits"
  - Reasoning: "Commit sha_abc123 modified auth logic 2h before failure"
  - Criteria: temporal (0.95), code_area (0.85), author_risk (0.6)
  - Score: 0.84
- **Artifact**: Recent commits (evidence, inline)
- **Artifact**: Suspicious commits with reasoning (evidence, inline)

**Child Span 3**: "K8s Analysis Enhancement"
- **Step**: "Correlate pod restarts with failures" (transformation)
- **Decision Step**: "Detect infrastructure issues"
- **Artifact**: Infrastructure analysis (evidence, inline)

**Child Span 4**: "Memory Bank Agent"
- **Step**: "Generate error signature embedding" (llm_call)
- **Step**: "Vector similarity search" (tool_call)
- **Artifact**: Similar historical cases (evidence, inline)

### 3.4 Phase 4: Synthesis

**Span**: "Report Generation"

**Step 1**: "Aggregate Evidence" (transformation)
- **Artifact**: Merged evidence JSON (evidence, inline)

**Step 2**: "Calculate Confidence Score" (decision)
- Reasoning: "Weighted sum with data completeness adjustment"
- Criteria: code (0.9, 0.3), git (0.85, 0.25), k8s (0.7, 0.2), historical (0.6, 0.15), completeness (0.95, 0.1)
- Score: 0.805
- **Artifact**: Confidence breakdown (evidence, inline)

**Step 3**: "Generate Root Cause Hypothesis" (llm_call)
- **Artifact**: LLM prompt (prompt, inline/external based on size)
- **Artifact**: LLM response (response, inline)
- Metadata: model, tokens, cost

**Step 4**: "Recommend Actions" (transformation)
- **Artifact**: Prioritized action list (evidence, inline)

### 3.5 Phase 5: Delivery & Learning

**Parent Span**: "Delivery Phase" (parallel delivery)

**Child Span 1**: "Webex Notification"
- **Step**: "Format card" (transformation)
- **Step**: "Send notification" (tool_call)

**Child Span 2**: "Dashboard Update"
- **Step**: "Update metrics" (tool_call)

**Child Span 3**: "Persistent Storage"
- **Step**: "Write to PostgreSQL" (tool_call)
- **Step**: "Store in Vector DB" (tool_call)
- **Step**: "Upload to S3" (tool_call)

### 3.6 Cross-Cutting Traces

**Error Handling**: Every timeout, retry, or fallback creates a step with reason
**Context Operations**: Track reads/writes to Investigation Context (shows data flow)

---

## 4. Storage Architecture

### 4.1 3-Tier Storage Strategy

#### Tier 1: Metadata Store (PostgreSQL)

**Purpose**: Fast querying and filtering

**Tables**:
```sql
CREATE TABLE rca_traces (
    trace_id UUID PRIMARY KEY,
    trace_type VARCHAR(50) NOT NULL,
    status VARCHAR(20) NOT NULL,

    -- Trigger info
    trigger_type VARCHAR(20) NOT NULL,
    trigger_source VARCHAR(50),
    triggered_by VARCHAR(255),
    triggered_at TIMESTAMP NOT NULL,

    -- Timing
    created_at TIMESTAMP NOT NULL,
    completed_at TIMESTAMP,
    duration_ms INTEGER,

    -- RCA metadata (indexed)
    job_id VARCHAR(255),
    build_number INTEGER,
    test_suite VARCHAR(100),

    -- Summary
    total_spans INTEGER,
    failed_spans INTEGER,
    confidence_score DECIMAL(3,2),
    data_completeness DECIMAL(3,2),
    root_cause TEXT,

    -- Reference to full trace
    trace_document_url TEXT
);

CREATE INDEX idx_traces_created_at ON rca_traces(created_at DESC);
CREATE INDEX idx_traces_job_id ON rca_traces(job_id);
CREATE INDEX idx_traces_trigger ON rca_traces(triggered_by, trigger_type);

CREATE TABLE rca_spans (
    span_id VARCHAR(255) PRIMARY KEY,
    trace_id UUID REFERENCES rca_traces(trace_id),
    parent_span_id VARCHAR(255),
    name VARCHAR(255) NOT NULL,
    span_type VARCHAR(50),
    status VARCHAR(20),
    start_time TIMESTAMP,
    end_time TIMESTAMP,
    duration_ms INTEGER,
    agent_type VARCHAR(100),
    span_document_url TEXT
);

CREATE INDEX idx_spans_trace ON rca_spans(trace_id);
CREATE INDEX idx_spans_type ON rca_spans(agent_type);
```

#### Tier 2: Blob Storage (S3)

**Purpose**: Complete trace documents and large artifacts

**Structure**:
```
Bucket: rca-traces/
├── {year}/{month}/{day}/
│   ├── {trace_id}/
│   │   ├── trace.json              # Complete trace document
│   │   ├── spans/
│   │   │   ├── {span_id}.json      # Individual span details
│   │   ├── artifacts/
│   │   │   ├── console_logs.txt
│   │   │   ├── pod_logs.txt
│   │   │   ├── llm_prompt.txt
│   │   │   └── metrics.json
```

**Storage Decision Logic**:
- **Inline** (<10KB): Test results, confidence scores, small evidence
- **External** (>10KB): Console logs, pod logs, full stack traces

#### Tier 3: Hot Cache (Redis) - Optional

**Purpose**: Fast retrieval of recent traces

**Pattern**:
```
Key: trace:{trace_id}
TTL: 1 hour
Value: Complete trace JSON

Key: trace_list:user:{user_email}
TTL: 5 minutes
Value: List of recent trace_ids
```

### 4.2 Retention Policy

- **Hot Cache (Redis)**: 1 hour
- **Metadata (PostgreSQL)**: 1 year
- **Full Traces (S3)**: 90 days (configurable)
- **Artifacts**: Same as full traces

---

## 5. Retrieval APIs

### 5.1 Core Endpoints

#### Get Trace by ID
```
GET /api/traces/{trace_id}?view=sre|developer&include=spans,steps,artifacts

Response (SRE View):
{
  "trace_id": "...",
  "summary": {
    "confidence": {"score": 0.82, "indicator": "🟢"},
    "root_cause": {...},
    "likely_culprit": {...}
  },
  "recommended_actions": [...],
  "evidence": {...}
}

Response (Developer View):
{
  "trace_id": "...",
  "performance": {...},
  "span_tree": {...},
  "agent_summary": {...},
  "warnings": [...],
  "raw_data": {...}
}
```

#### List Traces with Filtering
```
GET /api/traces?job_id=auth-service&triggered_by=sre@example.com&trigger_type=manual&confidence_score__gte=0.8&days=7&limit=20

Response:
{
  "traces": [...],
  "pagination": {"limit": 20, "next_cursor": "..."}
}
```

#### Get Trace Timeline
```
GET /api/traces/{trace_id}/timeline

Response:
{
  "timeline": [
    {
      "span_id": "...",
      "name": "RCA Pipeline Manager",
      "start": 0,
      "duration": 165000,
      "children": [...]
    }
  ]
}
```

#### Get Span Artifacts
```
GET /api/spans/{span_id}/artifacts

Response:
{
  "artifacts": [
    {
      "artifact_id": "...",
      "name": "Console Logs",
      "artifact_type": "log",
      "storage": {"strategy": "external_ref"},
      "download_url": "https://s3.../signed-url"
    }
  ]
}
```

#### Agent Performance Analytics
```
GET /api/traces/analytics/agent-performance?agent_type=code_expert&days=7

Response:
{
  "analytics": [
    {
      "agent_type": "code_expert",
      "executions": 150,
      "avg_duration": 35000,
      "p50": 32000,
      "p95": 45000,
      "p99": 58000,
      "timeouts": 2,
      "failures": 1
    }
  ]
}
```

#### Export Trace
```
GET /api/traces/{trace_id}/export?format=json|zip

Returns:
- JSON: Complete trace document
- ZIP: Trace + all artifacts bundled
```

### 5.2 Query Optimization

**Indexes**:
- `(job_id, created_at)` - Most common SRE query
- `(triggered_by, trigger_type)` - User's manual traces
- `(created_at DESC)` - Recent traces

**Caching Strategy**:
- Redis cache for recently accessed traces (1h TTL)
- Cache hit rate target: >80%

**Pagination**:
- Cursor-based (not offset) for large result sets
- Use `created_at` timestamp as cursor

---

## 6. Dual-Audience Views

### 6.1 SRE View (Actionable Insights)

**Purpose**: Help SREs quickly understand failure and take action

**Key Components**:
1. **Confidence Indicator**: 🟢 High (>0.75) | 🟡 Medium (0.5-0.75) | 🔴 Low (<0.5)
2. **Root Cause Card**: Primary hypothesis with clear explanation
3. **Likely Culprit**: Suspicious commit with author, timestamp, message
4. **Recommended Actions**: Prioritized list with time estimates and risk levels
5. **Evidence Summary**: High-level counts (test failures, code changes, infra status)
6. **Quality Indicator**: Data completeness, agent success rate, warnings

**What's Hidden**:
- Span tree and technical details
- Performance metrics
- Raw data and debug information

**Example UI**:
```
┌─────────────────────────────────────────┐
│ 🟢 High Confidence RCA (82%)            │
├─────────────────────────────────────────┤
│ Root Cause:                             │
│ NullPointerException in UserService     │
│ authenticate() - null check removed     │
│                                          │
│ Likely Culprit:                         │
│ 📝 Commit sha_abc123 by dev@example.com │
│ ⏰ 2 hours before failure               │
│                                          │
│ Recommended Actions:                    │
│ 1. ⚡ Revert commit or add null check   │
│    (5 min, low risk)                    │
│ 2. 🧪 Add test for null token case      │
│    (15 min, low risk)                   │
│                                          │
│ Evidence: ✅ Code ✅ Git ✅ K8s ✅ Tests │
│                                          │
│ [View Technical Details] [Export PDF]   │
└─────────────────────────────────────────┘
```

### 6.2 Developer View (Technical Depth)

**Purpose**: Debug the RCA system and understand agent reasoning

**Key Components**:
1. **Performance Metrics**: Phase breakdown, slowest agents, p95 timings
2. **Span Tree**: Full hierarchy with expand/collapse
3. **Decision Points**: Reasoning, criteria, scores for all decisions
4. **Agent Summary**: Success/failure status, timeouts, retries
5. **Context Operations**: Data flow between agents (reads/writes)
6. **Warnings & Errors**: All issues encountered during execution
7. **Raw Data Links**: Download complete trace JSON and artifacts

**View Modes**:
- **Span Tree**: Hierarchical view with nesting
- **Timeline**: Gantt chart showing parallel execution
- **Metrics**: Agent performance table

**Example UI**:
```
┌─────────────────────────────────────────┐
│ Trace: rca_550e8400-... [completed]    │
│ Duration: 2m 45s | Agents: 7/7 ✅      │
├─────────────────────────────────────────┤
│ [Timeline] [Span Tree] [Metrics] [Logs]│
├─────────────────────────────────────────┤
│ Performance:                            │
│ ███████░░░ Data Collection (27%)        │
│ ████████████░░ Analysis (44%)           │
│ ███████░ Synthesis (23%)                │
│ ██░ Delivery (6%)                       │
│                                          │
│ Span Tree:                              │
│ ▼ RCA Pipeline Manager [165s]           │
│   ▼ Data Collection [45s]               │
│     • Test Identifier [8.2s] ✅         │
│     • Jenkins Collector [12.5s] ✅      │
│     • Kubernetes Agent [24.3s] ✅       │
│   ▼ Analysis Phase [72s]                │
│     • Code Expert [37s] ✅              │
│       └─ Decision: Map tests (5.2s)    │
│       └─ Decision: Suspicious files     │
│     • Git Tracker [28s] ✅              │
│       └─ Waited for Code Expert (3s)   │
│       └─ Query Git history (8.5s)      │
│       └─ Decision: Suspicious commit    │
│                                          │
│ [Download Raw JSON] [Export Trace]      │
└─────────────────────────────────────────┘
```

---

## 7. Implementation Strategy

### 7.1 Phased Rollout (8 Weeks)

#### Phase 1: Foundation (Week 1-2)
**Goal**: Core trace library and storage backend

**Deliverables**:
- `TraceClient` class with span/step/artifact APIs
- `TraceStorageBackend` with PostgreSQL + S3 integration
- Database schema creation
- Basic instrumentation of RCA Pipeline Manager

**Success Criteria**:
- Can create and persist a complete trace
- Inline and external artifact storage working
- Retrieval from storage successful

#### Phase 2: Analysis Instrumentation (Week 3-4)
**Goal**: Capture agent decisions and reasoning

**Deliverables**:
- Instrument all analysis agents (Code Expert, Git Tracker, etc.)
- Decision point capture with reasoning and criteria
- LLM call tracing (prompts, responses, costs)
- Agent dependency tracking

**Success Criteria**:
- All agents produce detailed spans
- Decision reasoning captured for all key decisions
- LLM interactions fully traced

#### Phase 3: API & UI Integration (Week 5-6)
**Goal**: Build retrieval APIs and views

**Deliverables**:
- REST API endpoints for trace retrieval
- SRE view formatting logic
- Developer view formatting logic
- Frontend components (React)
- Timeline visualization (Gantt chart)

**Success Criteria**:
- Both views accessible via API
- UI renders traces correctly
- Performance: p95 retrieval <500ms

#### Phase 4: Testing & Rollout (Week 7-8)
**Goal**: Validate and deploy to production

**Deliverables**:
- Unit and integration tests
- Performance testing (overhead <5%)
- Feature flag implementation
- Gradual rollout configuration
- Monitoring dashboards (Grafana)

**Success Criteria**:
- All tests passing
- Performance overhead <5%
- Successfully deployed to 10% traffic

### 7.2 Technology Stack

**Trace Library**: Python (custom implementation)
**Storage**: PostgreSQL (metadata) + disk storage (documents) + Redis (cache)
**API**: FastAPI
**Frontend**: React + TypeScript
**Monitoring**: Prometheus + Grafana
**Feature Flags**: Config-based rollout

### 7.3 Code Structure

```
rca_system/
├── trace/
│   ├── trace_client.py          # Core tracing library
│   ├── storage_backend.py       # Storage abstraction
│   └── schemas.py               # Trace/span/step schemas
├── agents/
│   ├── code_expert_agent.py     # Instrumented agents
│   ├── git_tracker_agent.py
│   └── ...
├── api/
│   ├── trace_endpoints.py       # REST API
│   └── formatting.py            # View-specific formatting
├── frontend/
│   ├── components/
│   │   ├── TraceViewer.tsx
│   │   ├── SREView.tsx
│   │   └── DeveloperView.tsx
│   └── ...
├── monitoring/
│   ├── metrics.py               # Prometheus metrics
│   └── dashboards/
│       └── agent_tracer.json
└── tests/
    ├── test_trace_client.py
    ├── test_instrumentation.py
    └── test_retrieval_api.py
```

---

## 8. Testing Strategy

### 8.1 Unit Tests

**Coverage Target**: >90% for trace library

**Key Test Cases**:
- Trace creation and completion
- Span context manager (success and failure paths)
- Step creation (all types)
- Artifact storage (inline vs external)
- Decision point capture
- Error handling

### 8.2 Integration Tests

**Coverage**: End-to-end RCA pipeline with tracing

**Key Test Cases**:
- Complete RCA run produces valid trace
- All phases and agents instrumented correctly
- Decision reasoning captured
- Agent dependencies tracked
- Trace retrieval works
- Both views format correctly

### 8.3 Performance Tests

**Target**: <5% overhead on RCA execution time

**Key Test Cases**:
- Baseline vs traced execution time
- Concurrent trace writes (50 simultaneous RCAs)
- Large artifact handling (1MB console logs)
- Retrieval performance (p95 <500ms)

### 8.4 Rollout Testing

**Strategy**: Gradual rollout with feature flags

**Rollout Schedule**:
- **Week 7**: 10% of manual triggers only
- **Week 8**: 50% manual + 10% webhooks
- **Week 9**: 100% manual + 50% webhooks
- **Week 10+**: 100% all triggers

**Rollback Plan**:
- Feature flag kill switch (disable globally)
- Per-trigger-type rollout percentages
- Monitoring alerts for anomalies

---

## 9. Success Metrics

### 9.1 Technical Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Trace Completeness | >95% | % of RCA runs with complete traces |
| Performance Overhead | <5% | % increase in RCA execution time |
| Storage Efficiency | <1MB avg | Average trace size |
| Retrieval Speed | p95 <500ms | Time to fetch trace |
| Cache Hit Rate | >80% | Redis cache effectiveness |

### 9.2 Adoption Metrics

| Metric | Target | Timeline |
|--------|--------|----------|
| Developer Debug View Usage | >60% | Within 2 weeks of launch |
| SRE View Usage | >80% | Within 1 week of launch |
| Trace Exports | >20/week | Ongoing |
| Bug Reports Filed with Traces | >50% | Within 1 month |

### 9.3 Quality Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| SRE Satisfaction | >80% | Survey: "Traces help understand failures" |
| Developer Satisfaction | >75% | Survey: "Traces help debug RCA system" |
| Trace Accuracy | >90% | Human validation of decision reasoning |

### 9.4 Monitoring & Alerts

**Prometheus Metrics**:
- `rca_traces_created_total` (counter)
- `rca_trace_duration_seconds` (histogram)
- `rca_trace_overhead_percent` (gauge)
- `rca_trace_storage_size_bytes` (histogram)
- `rca_trace_retrievals_total` (counter)
- `rca_trace_cache_hits_total` (counter)

**Grafana Dashboard**: "Agent Tracer Health"
- Trace creation rate
- Completion status distribution
- Performance overhead gauge
- Storage size distribution
- Retrieval performance (p95)
- View usage (SRE vs Developer)

**Alerts**:
- Trace creation failure rate >5%
- Performance overhead >10%
- Retrieval p95 >1s
- Cache hit rate <60%

---

## 10. Integration Points

### 10.1 Webex Integration (High-Level)

**Approach**: Embed trace link in Webex RCA cards

**Webex Card Enhancement**:
```json
{
  "type": "AdaptiveCard",
  "body": [
    {
      "type": "TextBlock",
      "text": "🟢 RCA Complete (82% confidence)"
    },
    {
      "type": "TextBlock",
      "text": "Root Cause: NullPointerException in UserService"
    },
    {
      "type": "ActionSet",
      "actions": [
        {
          "type": "Action.OpenUrl",
          "title": "View Full RCA",
          "url": "https://dashboard.example.com/traces/rca_abc123?view=sre"
        },
        {
          "type": "Action.OpenUrl",
          "title": "Debug Details",
          "url": "https://dashboard.example.com/traces/rca_abc123?view=developer"
        }
      ]
    }
  ]
}
```

### 10.2 Dashboard Integration (High-Level)

**Approach**: Embed TraceViewer component in existing dashboard

**Dashboard Enhancement**:
- Add "View Trace" button to RCA report cards
- Modal or full-page trace viewer
- Defaults to SRE view, toggle to Developer view
- Persist view preference per user

**Implementation Note**: Details deferred to Phase 3

---

## 11. Security & Privacy

### 11.1 Data Sensitivity

**Sensitive Data in Traces**:
- User emails (triggered_by)
- Jenkins URLs
- Code commit messages
- Error messages (may contain secrets)

**Mitigation**:
- Redact sensitive patterns in artifacts (API keys, passwords)
- Role-based access control (RBAC) for trace retrieval
- Audit log for trace access

### 11.2 Access Control

**Permissions**:
- **view:traces:sre** - SRE view access
- **view:traces:developer** - Developer view access
- **admin:traces** - Full access + export

**Implementation**:
```python
@app.get("/api/traces/{trace_id}")
@require_permission("view:traces:sre")
async def get_trace(trace_id: str, view: str):
    if view == "developer":
        require_permission("view:traces:developer")
    # ...
```

---

## 12. Future Enhancements

### 12.1 Phase 2 Features (Post-MVP)

**Real-Time Trace Streaming**:
- WebSocket connection for live trace updates
- Show RCA progress in real-time

**Trace Comparison**:
- Compare two traces side-by-side
- Identify differences in agent behavior
- Useful for debugging regressions

**Trace Search**:
- Full-text search across traces
- Search by error message, file path, commit
- Elasticsearch integration

**Agent Performance Trends**:
- Historical performance tracking
- Detect performance degradations
- Automated alerts on anomalies

### 12.2 Phase 3 Features (Future)

**ML-Based Insights**:
- Predict likely root cause from trace patterns
- Identify recurring failure patterns
- Suggest agent optimizations

**Trace Replay**:
- Re-run RCA with same inputs
- Compare old vs new trace (for testing changes)

**Collaborative Features**:
- Add comments to traces
- Share trace with colleagues
- Mark traces as "good" or "bad" examples

---

## 13. Risks & Mitigations

| Risk | Impact | Probability | Mitigation |
|------|--------|-------------|------------|
| Performance degradation >5% | High | Medium | Thorough performance testing, feature flag rollback |
| Storage costs exceed budget | Medium | Low | Monitor costs, implement retention policies |
| Trace data exposes secrets | High | Low | Redaction, access control, audit logs |
| Adoption is low | Medium | Medium | Training sessions, documentation, Webex integration |
| Agent instrumentation bugs | Medium | Medium | Comprehensive testing, gradual rollout |

---

## 14. Dependencies

**External**:
- PostgreSQL (existing)
- S3 bucket (new, provision needed)
- Redis (optional, recommended)

**Internal**:
- RCA Agent system codebase access
- Jenkins API credentials
- Kubernetes API credentials

**Team**:
- Backend engineers (2-3)
- Frontend engineer (1)
- DevOps engineer (1 for infrastructure)

---

## 15. Open Questions

1. **Retention Policy**: Should high-confidence traces be kept longer than 90 days?
2. **Cost Budgeting**: What's the acceptable monthly cost for S3 storage?
3. **User Training**: Do we need formal training sessions or just documentation?
4. **Trace Sharing**: Should users be able to share traces outside the organization?
5. **Mobile View**: Do we need mobile-optimized trace viewer?

---

## 16. Approval & Sign-Off

| Role | Name | Status | Date |
|------|------|--------|------|
| Engineering Lead | | Pending | |
| Product Manager | | Pending | |
| SRE Lead | | Pending | |
| Security Review | | Pending | |

---

## 17. References

- [Agent Tracer Protocol](https://agent-trace.dev/)
- [Agent Tracer GitHub](https://github.com/cursor/agent-trace)
- [RCA Architecture v2.0 Spec](./RCA_Architecture_v2_Spec.md)
- [InfoQ Article](https://www.infoq.com/news/2026/02/agent-trace-cursor/)
- [Cursor Blog: Self-Driving Codebases](https://cursor.com/blog/self-driving-codebases)

---

## Appendix A: Example Trace

See `examples/sample_trace.json` for a complete example trace with all phases, spans, steps, and artifacts.

## Appendix B: API Reference

See `api/README.md` for complete API documentation with request/response examples.

## Appendix C: UI Mockups

See `design/mockups/` for detailed UI wireframes and component designs.
