# Intelligent Log Parser for RCA Agent - Design Brainstorm

## Executive Summary

Design an intelligent, heuristics-based log parser that:
1. Filters out reconciling noise and focuses on **real failures**
2. Extracts relevant failure contexts without overwhelming the LLM
3. Integrates with CodeX MCP server for code-level root cause analysis
4. Optimizes for context efficiency and accuracy

---

## 1. Problem Analysis

### Current Challenges
- **Log Volume**: Massive log files with repetitive reconciling patterns
- **Noise Ratio**: High ratio of benign reconciliation logs vs. actual failures
- **Context Overload**: Risk of exceeding LLM context limits
- **Code Correlation**: Need to link log errors to actual source code

### Observed Log Patterns (from debug/logs)

#### Benign Patterns (Filter Out)
```
- Reconciling loops: "retrying in Xs (N left)"
- Connection refused during startup: K8s API not ready yet
- Expected retries: API gateway initialization sequences
- Debug-level repeated messages
- Stack traces from controller-runtime setup
```

#### Real Failure Patterns (Focus On)
```
- Persistent errors after startup stabilization
- Fatal/panic level logs
- Unexpected exceptions outside retry loops
- Resource exhaustion indicators
- Service unavailability after grace period
- Authentication/authorization failures
- Data corruption or validation errors
```

---

## 2. Intelligent Log Parser Architecture

### Phase 1: Pre-Processing & Noise Filtering

#### A. Temporal Context Analysis
```
Goal: Identify startup vs. steady-state vs. failure windows

Heuristics:
1. Startup Window Detection (first 5-10 minutes)
   - High tolerance for connection refused errors
   - Ignore CRD creation retries
   - Filter K8s API unavailability

2. Steady-State Window (normal operations)
   - Low tolerance for errors
   - Focus on anomalies and deviations

3. Failure Window Detection
   - Identify error rate spikes
   - Detect cascading failures
   - Track error pattern changes
```

#### B. Pattern-Based Noise Filtering
```yaml
noise_patterns:
  reconcile_loops:
    - regex: "retrying in \d+s \(\d+ left\)"
    - threshold: >20 consecutive occurrences
    - action: collapse to summary

  startup_errors:
    - pattern: "dial tcp.*connect: connection refused"
    - time_window: first 10 minutes
    - severity_override: INFO

  controller_runtime_spam:
    - pattern: "controller-runtime.*was never called"
    - occurrence_limit: 1  # Show once, then suppress

  debug_noise:
    - level: DEBUG
    - filter_unless: contains_failure_keywords
```

#### C. Severity & Context Assessment
```python
def assess_log_severity(log_entry, context):
    """
    Multi-factor severity scoring (0-100)
    """
    base_severity = {
        'FATAL': 100,
        'PANIC': 100,
        'ERROR': 70,
        'WARN': 40,
        'INFO': 20,
        'DEBUG': 10
    }

    # Modifiers
    score = base_severity.get(log_entry.level, 0)

    # Increase if:
    - New error (not seen in last N minutes): +20
    - Error rate spike: +15
    - Multiple services affected: +10
    - Affects critical path: +20
    - Resource exhaustion keywords: +15

    # Decrease if:
    - During startup window: -30
    - Part of retry loop: -25
    - Expected transient error: -20

    return min(100, max(0, score))
```

### Phase 2: Intelligent Context Extraction

#### A. Failure Event Clustering
```python
class FailureCluster:
    """
    Group related log entries into coherent failure events
    """
    def __init__(self):
        self.primary_error = None
        self.related_logs = []
        self.time_window = timedelta(minutes=5)
        self.service_name = None
        self.error_signature = None

    def cluster_criteria(self, log1, log2):
        """
        Determine if two logs belong to same failure event
        """
        return (
            time_proximity(log1, log2) < self.time_window
            and service_match(log1, log2)
            and (
                error_type_match(log1, log2) or
                stack_trace_correlation(log1, log2) or
                keyword_correlation(log1, log2)
            )
        )

    def extract_context_window(self):
        """
        Extract +/- N lines around failure cluster
        """
        return {
            'before': self.get_preceding_logs(n=10),
            'during': self.related_logs,
            'after': self.get_following_logs(n=5),
            'metadata': self.extract_metadata()
        }
```

#### B. Context Window Extraction
```
For each failure event, extract:

1. Pre-Failure Context (10-20 lines before)
   - Last successful operations
   - State changes leading to failure
   - Configuration changes

2. Failure Context (exact error + related logs)
   - Primary error message
   - Stack traces (full or summarized)
   - Related errors in same time window

3. Post-Failure Context (5-10 lines after)
   - Recovery attempts
   - Cascading effects
   - System state after failure

4. Metadata Context
   - Service/component name
   - Timestamp
   - Log level
   - Source file + line number
   - Request/transaction IDs
```

#### C. Smart Summarization
```python
def summarize_repetitive_errors(error_group):
    """
    Collapse repetitive errors into summary
    """
    if len(error_group) > 5:
        return {
            'summary': f"Error repeated {len(error_group)} times",
            'first_occurrence': error_group[0],
            'last_occurrence': error_group[-1],
            'sample_traces': error_group[::len(error_group)//3][:3],
            'pattern': extract_error_pattern(error_group)
        }
    return error_group
```

### Phase 3: LLM Integration Strategy

#### A. Context-Aware Chunking
```python
class LogContextBuilder:
    """
    Build LLM-optimized context from filtered logs
    """
    MAX_TOKENS = 4000  # Reserve space for analysis

    def build_context(self, failure_clusters):
        """
        Priority-based context building
        """
        context = {
            'summary': self.build_executive_summary(failure_clusters),
            'critical_failures': [],
            'related_context': [],
            'metadata': {}
        }

        token_budget = self.MAX_TOKENS

        # Priority 1: Critical failures (highest severity)
        for cluster in sorted(failure_clusters, key=lambda x: x.severity, reverse=True):
            if token_budget <= 0:
                break

            cluster_context = cluster.extract_context_window()
            tokens = estimate_tokens(cluster_context)

            if tokens <= token_budget:
                context['critical_failures'].append(cluster_context)
                token_budget -= tokens

        # Priority 2: Related context (medium severity)
        # Add if space available

        return context
```

#### B. Structured Output for LLM
```json
{
  "log_analysis_context": {
    "executive_summary": {
      "total_log_entries": 10000,
      "filtered_to": 50,
      "failure_clusters": 3,
      "time_range": "2025-09-17 15:51:40 to 15:58:30",
      "affected_services": ["apigwmgr", "srms", "etcd"]
    },
    "failure_events": [
      {
        "id": "failure-001",
        "severity": 85,
        "service": "apigwmgr",
        "error_type": "API Connection Failure",
        "timestamp": "2025-09-17T15:51:48.612440295Z",
        "error_message": "failed to create crd: dial tcp connection refused",
        "context": {
          "before": [...],
          "during": [...],
          "after": [...]
        },
        "metadata": {
          "file": "agent.go",
          "line": 275,
          "component": "CRD Reconciler",
          "request_id": null
        },
        "analysis_hints": {
          "error_pattern": "repeated_connection_failure",
          "potential_causes": ["k8s API server not ready", "network issue", "wrong endpoint"],
          "related_code_paths": ["agent.go:275", "init.go:110"]
        }
      }
    ],
    "patterns_identified": {
      "repetitive_errors": [
        {
          "pattern": "failed to create crd: dial tcp connection refused",
          "occurrences": 150,
          "time_span": "7 seconds",
          "analysis": "Startup phase - K8s API not ready"
        }
      ]
    }
  }
}
```

---

## 3. CodeX MCP Server Integration

### Workflow for Code-Level RCA

```python
class CodeLevelRCAAnalyzer:
    """
    Bridge between log parser and CodeX MCP server
    """
    def __init__(self, codex_mcp_client):
        self.codex = codex_mcp_client

    async def analyze_failure_with_code(self, failure_event):
        """
        Multi-step analysis leveraging CodeX
        """
        # Step 1: Extract code location hints from logs
        code_hints = self.extract_code_hints(failure_event)
        # Examples: "agent.go:275", "init.go:110"

        # Step 2: Use CodeX to find relevant code
        relevant_symbols = []
        for hint in code_hints:
            file_path = hint['file']
            line_num = hint['line']

            # Get symbol at location
            symbol = await self.codex.find_symbol_at_location(
                file_path=file_path,
                line_number=line_num
            )
            relevant_symbols.append(symbol)

        # Step 3: Expand to related code
        related_code = []
        for symbol in relevant_symbols:
            # Get calling functions
            callers = await self.codex.find_referencing_symbols(symbol.name_path)

            # Get called functions
            callees = await self.codex.get_symbols_overview(
                file_path=symbol.file_path,
                depth=2
            )

            related_code.extend([callers, callees])

        # Step 4: Build comprehensive RCA context
        return {
            'failure_event': failure_event,
            'code_locations': relevant_symbols,
            'call_graph': self.build_call_graph(relevant_symbols, related_code),
            'potential_fixes': await self.suggest_fixes(failure_event, relevant_symbols)
        }

    def extract_code_hints(self, failure_event):
        """
        Extract file:line references from logs
        """
        hints = []

        # Pattern 1: Direct file:line references in logs
        # Example: "caller":"agent.go:275"
        caller_pattern = r'caller["\s:]+([a-zA-Z0-9_/.-]+\.go):(\d+)'

        # Pattern 2: Stack traces
        # Example: "agent.go:275 +0x..."
        stack_pattern = r'([a-zA-Z0-9_/.-]+\.go):(\d+)'

        # Pattern 3: Error messages with function names
        # Can correlate function names to code via CodeX

        for log in failure_event['context']['during']:
            matches = re.findall(caller_pattern, log) + \
                     re.findall(stack_pattern, log)

            for file, line in matches:
                hints.append({
                    'file': file,
                    'line': int(line),
                    'log_context': log
                })

        return hints
```

### CodeX Query Strategy

```yaml
query_sequence:
  step_1_locate:
    tool: find_symbol
    purpose: "Find error-throwing code"
    input: "File path + line number from logs"

  step_2_understand:
    tool: get_symbols_overview
    purpose: "Understand surrounding context"
    input: "File containing error + depth=2"

  step_3_trace_callers:
    tool: find_referencing_symbols
    purpose: "Who called this failing code?"
    input: "Symbol name from step 1"

  step_4_trace_callees:
    tool: get_symbols_overview
    purpose: "What does this code call?"
    input: "Symbol body from step 1"

  step_5_find_similar:
    tool: search_for_pattern
    purpose: "Find similar error handling patterns"
    input: "Error message or pattern"
```

---

## 4. Heuristics for Real Failure Detection

### Rule-Based System

```python
class FailureDetectionHeuristics:
    """
    Sophisticated heuristics for distinguishing real failures from noise
    """

    def is_real_failure(self, log_entry, context) -> bool:
        """
        Multi-criteria failure detection
        """
        # Rule 1: Time-Based (is system stable?)
        if self.is_startup_phase(context):
            return self.is_startup_failure(log_entry)

        # Rule 2: Pattern-Based
        if self.is_known_benign_pattern(log_entry):
            return False

        # Rule 3: Frequency-Based
        if self.is_transient_error(log_entry, context):
            return False

        # Rule 4: Severity-Based
        if log_entry.level in ['FATAL', 'PANIC']:
            return True

        # Rule 5: Impact-Based
        if self.causes_service_degradation(log_entry, context):
            return True

        # Rule 6: Persistence-Based
        if self.error_persists_after_retries(log_entry, context):
            return True

        return self.ml_based_classification(log_entry, context)

    def is_startup_failure(self, log_entry):
        """
        Different rules for startup phase
        """
        # Allow connection failures during first 10 minutes
        # But flag if error persists after startup

        startup_grace_period = timedelta(minutes=10)
        time_since_start = log_entry.timestamp - context.start_time

        if time_since_start < startup_grace_period:
            # High tolerance during startup
            return log_entry.level in ['FATAL', 'PANIC']
        else:
            # Normal rules apply
            return log_entry.level in ['ERROR', 'FATAL', 'PANIC']

    def is_transient_error(self, log_entry, context, window=timedelta(minutes=5)):
        """
        Check if error resolves itself
        """
        # Look ahead in time window
        future_logs = context.get_logs_after(
            log_entry.timestamp,
            window=window
        )

        # Check if same error stops appearing
        same_errors = [log for log in future_logs
                      if log.error_signature == log_entry.error_signature]

        # If error disappears and success logs appear, it's transient
        success_indicators = ['successfully', 'created', 'started', 'ready']
        has_recovery = any(
            any(indicator in log.message.lower() for indicator in success_indicators)
            for log in future_logs
        )

        return len(same_errors) == 0 and has_recovery

    def error_persists_after_retries(self, log_entry, context, retry_limit=10):
        """
        Check if error continues after reasonable retry attempts
        """
        # Find retry pattern
        retry_pattern = r'retrying in \d+s \((\d+) left\)'

        # Track retries for this error
        error_occurrences = context.find_similar_errors(
            log_entry,
            time_window=timedelta(minutes=5)
        )

        # If error occurs more than retry_limit times, it's persistent
        return len(error_occurrences) > retry_limit
```

### ML-Based Enhancement (Future)

```python
class MLFailureClassifier:
    """
    Machine learning model to improve heuristics over time
    """
    def __init__(self):
        self.model = None  # Load pre-trained model

    def extract_features(self, log_entry, context):
        """
        Feature engineering for ML classification
        """
        return {
            'log_level': self.encode_level(log_entry.level),
            'error_frequency': context.error_frequency(log_entry),
            'time_since_start': context.time_since_start(log_entry),
            'service_health': context.service_health_score(),
            'error_uniqueness': context.error_uniqueness(log_entry),
            'has_retry_pattern': self.has_retry_pattern(log_entry),
            'stack_trace_depth': len(log_entry.stack_trace),
            'error_persistence': context.error_persistence(log_entry),
        }

    def predict_failure_probability(self, log_entry, context):
        """
        Return probability that this is a real failure (0-1)
        """
        features = self.extract_features(log_entry, context)
        return self.model.predict_proba(features)[1]
```

---

## 5. Implementation Strategy

### Phase 1: Core Parser (Week 1-2)
```python
# Components:
1. Log Ingestion Pipeline
   - File readers for various log formats
   - Streaming parser for large files
   - Timestamp normalization

2. Noise Filter Engine
   - Pattern-based filters
   - Temporal context analysis
   - Severity assessment

3. Failure Cluster Detection
   - Time-window clustering
   - Service-based grouping
   - Error signature matching
```

### Phase 2: Context Extraction (Week 2-3)
```python
# Components:
1. Context Window Builder
   - Pre/during/post failure extraction
   - Smart summarization
   - Token budget management

2. Metadata Enrichment
   - Service name extraction
   - Code location hints
   - Related error correlation

3. LLM Context Formatter
   - Structured JSON output
   - Priority-based selection
   - Token-efficient encoding
```

### Phase 3: CodeX Integration (Week 3-4)
```python
# Components:
1. Code Hint Extractor
   - Regex-based file:line extraction
   - Function name mapping
   - Stack trace parsing

2. CodeX Query Engine
   - Symbol lookup
   - Reference tracing
   - Call graph building

3. RCA Report Generator
   - Combine log + code context
   - Generate fix suggestions
   - Provide debugging steps
```

### Phase 4: RCA Agent Integration (Week 4-5)
```python
# Components:
1. Agent Interface
   - Define RCA Agent API
   - Integrate log parser
   - Integrate CodeX queries

2. Workflow Orchestration
   - Multi-step RCA pipeline
   - Parallel analysis tasks
   - Result aggregation

3. Output Formatting
   - Human-readable reports
   - LLM-optimized context
   - Actionable recommendations
```

---

## 6. Configuration & Tuning

### Configuration Schema

```yaml
log_parser_config:
  filtering:
    startup_grace_period_minutes: 10
    max_retry_threshold: 20
    noise_collapse_threshold: 5

  context_extraction:
    context_window_before: 10
    context_window_after: 5
    max_stack_trace_lines: 50

  llm_integration:
    max_tokens_per_failure: 800
    total_context_budget: 4000
    priority_cutoff_severity: 60

  codex_integration:
    max_code_locations_per_failure: 5
    expand_to_callers: true
    expand_to_callees: true
    max_call_graph_depth: 2

  failure_detection:
    severity_thresholds:
      fatal: 100
      panic: 100
      error: 70
      warn: 40

    scoring_modifiers:
      new_error_boost: 20
      rate_spike_boost: 15
      startup_penalty: -30
      retry_loop_penalty: -25
```

### Tuning Strategies

```python
class LogParserTuner:
    """
    Adaptive tuning based on feedback
    """
    def __init__(self, config):
        self.config = config
        self.feedback_history = []

    def collect_feedback(self, analysis_result, human_assessment):
        """
        Learn from human corrections
        """
        self.feedback_history.append({
            'result': analysis_result,
            'correct': human_assessment['was_correct'],
            'missed': human_assessment['missed_failures'],
            'false_positives': human_assessment['false_positives']
        })

    def adjust_thresholds(self):
        """
        Adjust configuration based on feedback
        """
        # If too many false positives, increase severity threshold
        # If missing real failures, decrease threshold
        # If context too large, reduce window sizes
        pass
```

---

## 7. Example End-to-End Flow

### Input: Raw Logs
```
528 lines from apigwmgr.log containing:
- 150+ repeated "failed to create crd" errors
- 10 debug messages
- 2 info messages
```

### After Parsing & Filtering
```json
{
  "filtered_failures": [
    {
      "id": "F001",
      "summary": "Persistent CRD creation failure (150 occurrences in 7 sec)",
      "severity": 65,  # Lowered due to startup context
      "analysis": "Startup phase - K8s API not ready",
      "recommendation": "Monitor for resolution after startup completes"
    }
  ],
  "suppressed_noise": {
    "debug_messages": 10,
    "repetitive_patterns": 140
  }
}
```

### After CodeX Integration
```json
{
  "failure_id": "F001",
  "log_context": {...},
  "code_context": {
    "error_location": {
      "file": "agent.go",
      "line": 275,
      "function": "createCRD",
      "code": "if err := r.Create(ctx, crd); err != nil { ... }"
    },
    "calling_context": {
      "caller": "agent.go:246 - autoconfig()",
      "purpose": "Initialize CRDs as first master"
    },
    "related_code": {
      "retry_logic": "init.go:110 - Starting CRD Reconciler",
      "error_handling": "agent.go:275 - logs error but continues"
    }
  },
  "root_cause_analysis": {
    "likely_cause": "K8s API server not available during startup",
    "evidence": [
      "Error: 'dial tcp connection refused'",
      "Timing: Occurs during first 7 seconds",
      "Pattern: Resolves after API server becomes ready"
    ],
    "recommendation": "No action needed - expected startup behavior",
    "monitoring": "Alert if persists beyond 10 minute startup window"
  }
}
```

---

## 8. Performance Considerations

### Scalability
```
- Streaming log processing (avoid loading entire file)
- Parallel processing of multiple log files
- Incremental analysis (process only new logs)
- Index-based lookups for pattern matching
```

### Token Efficiency
```
- Aggressive noise filtering (80-95% reduction)
- Smart summarization of repetitive errors
- Priority-based context selection
- Token budget enforcement
```

### Response Time
```
- Fast path for common patterns (<100ms)
- Incremental processing for large logs
- Caching of analysis results
- Lazy CodeX queries (only when needed)
```

---

## 9. Integration with Existing RCA Agent

### Proposed Architecture

```
┌─────────────────┐
│  RCA Agent      │
│  (Main)         │
└────────┬────────┘
         │
         ├──────────────┐
         │              │
┌────────▼────────┐ ┌──▼──────────────┐
│ Log Parser      │ │ CodeX MCP       │
│ Agent           │ │ Server          │
│                 │ │                 │
│ - Noise Filter  │ │ - Symbol Lookup │
│ - Cluster       │ │ - Call Graph    │
│ - Extract       │ │ - Code Context  │
└────────┬────────┘ └──┬──────────────┘
         │              │
         └──────┬───────┘
                │
         ┌──────▼──────┐
         │  RCA Report │
         │  Generator  │
         └─────────────┘
```

### Agent Communication Protocol

```python
class RCAAgentIntegration:
    """
    Integration point for RCA Agent
    """
    async def analyze_logs(self, log_files: List[str]) -> Dict:
        """
        Main entry point for RCA Agent
        """
        # Step 1: Parse and filter logs
        log_parser = IntelligentLogParser()
        failure_clusters = await log_parser.parse_and_filter(log_files)

        # Step 2: Build LLM context
        context_builder = LogContextBuilder()
        llm_context = context_builder.build_context(failure_clusters)

        # Step 3: Integrate with CodeX
        code_analyzer = CodeLevelRCAAnalyzer(codex_mcp_client)
        enhanced_context = []
        for failure in llm_context['critical_failures']:
            code_context = await code_analyzer.analyze_failure_with_code(failure)
            enhanced_context.append(code_context)

        # Step 4: Return structured context for RCA Agent
        return {
            'log_summary': llm_context['summary'],
            'failures_with_code': enhanced_context,
            'recommendations': self.generate_recommendations(enhanced_context)
        }
```

---

## 10. Future Enhancements

### Short-Term (1-2 months)
- [ ] Add support for more log formats (JSON, syslog, etc.)
- [ ] Implement ML-based failure classification
- [ ] Build interactive tuning interface
- [ ] Add real-time streaming analysis

### Medium-Term (3-6 months)
- [ ] Cross-service correlation (trace distributed failures)
- [ ] Automated fix suggestion using CodeX
- [ ] Integration with monitoring/alerting systems
- [ ] Historical pattern learning

### Long-Term (6-12 months)
- [ ] Predictive failure detection
- [ ] Automated remediation suggestions
- [ ] Multi-language code support
- [ ] Visual RCA dashboards

---

## 11. Success Metrics

### Accuracy Metrics
```
- Precision: % of flagged failures that are real (target: >90%)
- Recall: % of real failures detected (target: >95%)
- False Positive Rate: (target: <5%)
```

### Efficiency Metrics
```
- Log Reduction: % of logs filtered out (target: 80-95%)
- Context Size: Tokens used per analysis (target: <4000)
- Processing Time: Time to analyze logs (target: <30s for 10MB)
```

### Usefulness Metrics
```
- Code Location Accuracy: % correct file:line refs (target: >85%)
- RCA Completeness: % of failures with full RCA (target: >80%)
- Actionability: % of analyses with concrete next steps (target: >90%)
```

---

## Conclusion

This intelligent log parser design provides:

1. **Effective Noise Reduction**: 80-95% log reduction through sophisticated heuristics
2. **Smart Context Extraction**: Priority-based, token-efficient context for LLM
3. **Deep Code Integration**: Seamless CodeX integration for code-level RCA
4. **Scalable Architecture**: Handles large log volumes efficiently
5. **Adaptive Learning**: Improves accuracy through feedback

The design balances sophistication with practicality, providing immediate value while allowing for future enhancements.
