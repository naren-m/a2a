# Log Parser v6 - Incremental Intelligence Design

**Date:** 2025-02-07
**Status:** Design Complete - Ready for Implementation
**Author:** Enhanced from v5 validation and external analysis research

---

## Executive Summary

Log Parser v6 extends the proven v5 architecture with intelligent capabilities learned from industry tools (Ollama-based analyzer, STRESSED security analyzer). The core innovation: **single-pass incremental learning** that builds organizational knowledge with each run while maintaining v5's file-based simplicity.

**Key Enhancements:**
- **Confidence scoring** - Statistical assessment of finding reliability (0-100 scale)
- **Impact assessment** - Business/system impact beyond simple occurrence counts
- **Predictive patterns** - Detect error acceleration, cascading failures, resource exhaustion
- **Baseline learning** - Distinguish normal background noise from genuine anomalies
- **Correlation discovery** - Identify cross-service failure relationships

**Design Philosophy:**
- Single-pass execution (no separate Phase 2)
- File-based knowledge storage (no database required)
- Simple accumulation (baseline grows indefinitely)
- Non-invasive extension of v5 (core parsing unchanged)
- Statistical methods only (no LLM dependencies)

---

## Architecture Overview

### Single-Pass Incremental Learning Flow

```
python log_parser_v6.py /path/to/debug

1. Check for existing knowledge base (~/.log_parser/)
   ├─ Load baseline.json (if exists)
   └─ Load correlations.json (if exists)

2. Parse logs using proven v5 logic
   ├─ LogEntry objects
   ├─ Noise filtering (retry loops, startup errors)
   └─ FailureGroup clustering

3. Enhance each FailureGroup (NEW)
   ├─ Confidence scoring (4 weighted factors)
   ├─ Impact assessment (criticality + duration + operations)
   └─ Predictive pattern detection (5 pattern types)

4. Anomaly detection (if baseline exists)
   ├─ Compare against historical patterns
   ├─ Flag: normal | elevated | high | anomalous
   └─ Add anomaly_status to each group

5. Correlation discovery
   ├─ Detect temporal relationships (A → B)
   ├─ Find cascade chains (A → B → C)
   └─ Update correlations.json

6. Update knowledge base
   ├─ Accumulate patterns in baseline.json
   ├─ Update correlation evidence
   └─ Create backups before writing

7. Output enhanced analysis
   └─ log_analysis_v6.json (backward compatible with v5 + new fields)
```

---

## Component Design

### 1. Confidence Scoring System

**Purpose:** Assign reliability scores (0-100) to each failure group.

**Scoring Factors:**

| Factor | Weight | High Confidence | Low Confidence |
|--------|--------|-----------------|----------------|
| Repetition Consistency | 40% | Regular intervals or bursts | Sporadic, random |
| Error Signature Stability | 30% | Identical error messages | Wide variation |
| Code Location Specificity | 20% | Specific file:line refs | Generic errors |
| Service Impact Breadth | 10% | Critical K8s components | Obscure services |

**Algorithm:**
```python
confidence_score = (
    repetition_consistency * 0.4 +
    signature_stability * 0.3 +
    code_specificity * 0.2 +
    service_impact * 0.1
) * 100  # Scale to 0-100
```

**Output Example:**
```json
{
  "confidence_score": 92,
  "confidence_breakdown": {
    "repetition_consistency": 95,
    "signature_stability": 90,
    "code_specificity": 85,
    "service_impact": 80
  }
}
```

---

### 2. Impact Assessment System

**Purpose:** Measure actual business/system impact beyond occurrence counts.

**Impact Dimensions:**

**Temporal Spread**
- Duration: How long did problem persist? (<5min=transient, 5-60min=sustained, >60min=chronic)
- Density: Errors per minute (<1=sporadic, 1-10=moderate, >10=flooding)

**Service Criticality Tiers**
- **Tier 1 (Critical):** kubese-admission, kube-apiserver, etcd - 4x multiplier
- **Tier 2 (High):** cachemgr, apigwmgr, sp-controller - 2x multiplier
- **Tier 3 (Medium):** bifrost, csi, monitoring - 1.5x multiplier
- **Tier 4 (Low):** logging, debug tools - 1x multiplier

**Affected Operations**
- Parse error messages for blocked operations:
  - Resource creation (CRDs, pods, storage)
  - Authentication/authorization
  - Data access
  - Network connectivity

**Cascade Potential**
- Dependency graph analysis
- Services that are dependencies for others get higher scores

**Impact Score Formula:**
```python
impact_score = (
    duration_score * 0.3 +
    density_score * 0.2 +
    criticality_tier * 0.3 +
    blocked_operations * 0.1 +
    cascade_potential * 0.1
) * 10  # Scale to 0-100
```

**Output Example:**
```json
{
  "impact_metrics": {
    "impact_score": 87,
    "duration_minutes": 78,
    "error_rate_per_min": 17.5,
    "service_tier": 1,
    "blocked_operations": ["namespace_access", "api_group_discovery"],
    "cascade_risk": "high"
  }
}
```

---

### 3. Predictive Pattern Detection

**Purpose:** Identify warning signs of impending failures or cascading issues.

**Pattern Detectors:**

**1. Error Rate Acceleration**
- Track error frequency in time buckets (5-min windows)
- Detect exponential growth: errors/min doubling/tripling each bucket
- Warning: "Service crash likely imminent"

**2. Cascading Failure Sequence**
- Build timeline across all services
- Detect propagation: Service A fails → Service B fails within minutes
- Warning: "Cascading failure - N services affected in sequence"

**3. Resource Exhaustion Indicators**
- "connection refused" + increasing frequency = connection pool exhaustion
- "timeout" + increasing duration = queue saturation
- Explicit messages: "out of memory", "disk full"

**4. Retry Storm Detection**
- Multiple services retrying same failed operation
- Exponentially increasing load on failing service
- Warning: "Retry storm amplifying load"

**5. Silent Degradation**
- Error count stable but error *types* increasing
- Multiple subsystems failing simultaneously
- Warning: "Service degradation - multiple subsystems failing"

**Output Example:**
```json
{
  "predictions": {
    "flags": [
      {
        "type": "error_rate_acceleration",
        "severity": "warning",
        "confidence": 78,
        "message": "Error rate increased 3.2x over 30 minutes",
        "time_window": "15:53 - 16:23"
      },
      {
        "type": "cascading_failure",
        "severity": "critical",
        "confidence": 85,
        "message": "Failure cascade: kubese-admission → cachemgr → apigwmgr",
        "affected_services": ["kubese-admission", "cachemgr", "apigwmgr"]
      }
    ]
  }
}
```

---

### 4. Baseline Learning System

**Purpose:** Learn what's "normal background noise" vs. genuine anomalies.

**Baseline Construction:**

**Pattern Fingerprinting**
- Fingerprint: `service_name:error_pattern` (e.g., "kubese-admission:failed_to_get_namespace")
- Track occurrences per run
- Build frequency distribution over time

**Statistical Normal Range**
- **Median occurrences:** Middle value across all runs
- **Percentile ranges:** P25, P75 (interquartile range)
- **Max ever seen:** Historical maximum
- **Frequency:** Appears in X% of runs

**Classification Thresholds:**

| Frequency | Classification | Meaning |
|-----------|---------------|---------|
| >80% of runs | Always Present | Normal background noise |
| 40-80% of runs | Frequent | Common issue |
| 10-40% of runs | Occasional | Intermittent problem |
| <10% of runs | Rare | Unusual occurrence |

| Occurrence Level | Threshold | Interpretation |
|-----------------|-----------|----------------|
| Normal | Within P25-P75 | Expected range |
| Elevated | P75 to 2×P75 | Above normal |
| High | 2×P75 to historical max | Concerning |
| Anomalous | Exceeds historical max | Never seen this many |

**Baseline Accumulation (Simple Addition):**
- Each run appends to `occurrences_history` array
- Stats recalculated with each update
- No expiry - baseline grows indefinitely
- Outliers NOT excluded (full historical record)

**baseline.json Structure:**
```json
{
  "version": "1.0",
  "first_created": "2025-02-07T10:00:00Z",
  "last_updated": "2025-02-15T14:30:00Z",
  "total_runs": 8,

  "runs_metadata": [
    {
      "run_id": 1,
      "timestamp": "2025-02-07T10:00:00Z",
      "bundle_path": "/path/to/debug",
      "total_errors": 5195,
      "failure_groups": 21
    }
  ],

  "patterns": {
    "kubese-admission:failed_to_get_namespace": {
      "first_seen": "2025-02-07T10:00:00Z",
      "last_seen": "2025-02-15T14:30:00Z",
      "total_observations": 8,
      "occurrences_history": [1367, 45, 80, 1200, 60, 55, 70, 1500],
      "stats": {
        "min": 45,
        "max": 1500,
        "median": 75,
        "p25": 57,
        "p75": 1283,
        "mean": 547
      },
      "service": "kubese-admission",
      "error_pattern": "failed_to_get_namespace",
      "category": "kubernetes",
      "typical_code_location": "resource.go:835"
    }
  }
}
```

**Anomaly Detection Logic:**
```python
def detect_anomaly(current_count, baseline_pattern):
    if baseline_pattern['total_observations'] < 3:
        return "insufficient_data"

    p75 = baseline_pattern['stats']['p75']
    max_seen = baseline_pattern['stats']['max']

    if current_count <= p75:
        return "normal"
    elif current_count <= 2 * p75:
        return "elevated"
    elif current_count <= max_seen:
        return "high"
    else:
        return "anomalous"  # Never seen this many!
```

---

### 5. Correlation Discovery System

**Purpose:** Discover cross-service failure relationships and cascade patterns.

**Detection Methods:**

**1. Temporal Relationship Discovery**
- Build failure timeline from all FailureGroups
- For each service pair (A, B):
  - Check if B's errors started after A's
  - Measure time gap between first errors
  - Track consistency across error bursts

**2. Threshold-Based Triggers**
- Pattern: "Service A exceeds N errors → Service B fails"
- Track occurrence thresholds that precede cascades
- Example: "kubese-admission >1000 errors" → "cachemgr failures"

**3. Cascade Chain Detection**
- Identify multi-hop failures: A → B → C
- Track propagation delays
- Build dependency graphs

**Correlation Strength Scoring:**
```python
correlation_strength = (
    temporal_consistency * 0.4 +      # How often B follows A
    threshold_precision * 0.3 +        # Clear threshold trigger
    time_gap_consistency * 0.3         # Consistent delay pattern
)
```

**correlations.json Structure:**
```json
{
  "version": "1.0",
  "last_updated": "2025-02-15T14:30:00Z",
  "total_runs_analyzed": 8,

  "correlations": [
    {
      "correlation_id": "CORR001",
      "pattern": "kubese-admission_high_errors → cachemgr_failures",
      "trigger_service": "kubese-admission",
      "affected_service": "cachemgr",
      "trigger_condition": {
        "error_pattern": "failed_to_get_namespace",
        "threshold": 1000,
        "operator": "greater_than"
      },
      "effect": {
        "error_pattern": "failed_to_get_node",
        "typical_delay_minutes": 5,
        "delay_range": [2, 15]
      },
      "evidence": {
        "observed_in_runs": 6,
        "total_runs": 8,
        "correlation_strength": 0.85,
        "last_observed": "2025-02-15T14:30:00Z"
      },
      "root_cause_hint": "API server unreachable affects both admission and cache services"
    },

    {
      "correlation_id": "CORR002",
      "pattern": "kubese-admission → apigwmgr → sp-controller cascade",
      "type": "cascade_chain",
      "services": ["kubese-admission", "apigwmgr", "sp-controller"],
      "cascade_sequence": [
        {
          "service": "kubese-admission",
          "error_pattern": "failed_to_get_namespace",
          "typical_delay_from_start": 0
        },
        {
          "service": "apigwmgr",
          "error_pattern": "crd_creation_failed",
          "typical_delay_from_start": 3
        },
        {
          "service": "sp-controller",
          "error_pattern": "failed_to_deploy_bootstrap",
          "typical_delay_from_start": 8
        }
      ],
      "evidence": {
        "observed_in_runs": 5,
        "total_runs": 8,
        "correlation_strength": 0.78
      }
    }
  ]
}
```

---

## File Structure & Schemas

### Directory Layout

```
# User's working directory
/path/to/debug/
  ├─ logs/                         # Input logs (existing)
  └─ data/
       └─ log_analysis_v6.json     # Enhanced output

# Persistent knowledge base (shared across all runs)
~/.log_parser/                     # Default location (configurable)
  ├─ baseline.json                 # Accumulated normal patterns
  ├─ baseline.json.backup          # Auto-backup before updates
  ├─ correlations.json             # Discovered failure relationships
  └─ config.json                   # Parser configuration
```

### Enhanced Output Schema (log_analysis_v6.json)

```json
{
  "metadata": {
    "version": "6.0",
    "generated_at": "2025-02-15T14:30:00Z",
    "bundle_path": "/path/to/debug",
    "processing_time_seconds": 2.4,
    "baseline_available": true,
    "run_id": 8
  },

  "summary": {
    "total_logs": 95762,
    "error_entries": 5195,
    "failure_groups": 21,
    "time_range": {
      "start": "2025-09-16T18:39:07",
      "end": "2025-09-17T17:12:36"
    },
    "anomalies_detected": 3,
    "correlations_matched": 2
  },

  "failure_groups": [
    {
      // === Existing v5 fields (unchanged) ===
      "id": "FG4301",
      "service": "kubese-admission",
      "error_pattern": "failed_to_get_namespace",
      "category": "kubernetes",
      "occurrences": 1367,
      "time_window": {
        "start": "2025-09-17T15:53:37",
        "end": "2025-09-17T17:12:35",
        "duration_minutes": 78
      },
      "sample_errors_with_context": [...],
      "code_locations": [...],

      // === NEW v6 enhancement fields ===
      "confidence_score": 92,
      "confidence_breakdown": {
        "repetition_consistency": 95,
        "signature_stability": 90,
        "code_specificity": 85,
        "service_impact": 80
      },

      "impact_metrics": {
        "impact_score": 87,
        "duration_minutes": 78,
        "error_rate_per_min": 17.5,
        "service_tier": 1,
        "blocked_operations": ["namespace_access", "api_group_discovery"],
        "cascade_risk": "high"
      },

      "anomaly_status": {
        "classification": "anomalous",
        "baseline_comparison": {
          "historical_median": 75,
          "historical_p75": 150,
          "historical_max": 1200,
          "current_count": 1367,
          "deviation": "exceeds_max"
        },
        "severity": "critical",
        "message": "Error count (1367) exceeds historical maximum (1200)"
      },

      "predictions": {
        "flags": [
          {
            "type": "error_rate_acceleration",
            "severity": "warning",
            "confidence": 78,
            "message": "Error rate increased 3.2x over 30 minutes",
            "time_window": "15:53 - 16:23"
          }
        ],
        "correlation_warnings": [
          {
            "correlation_id": "CORR001",
            "message": "Exceeds threshold - cachemgr failures expected within 2-15 min",
            "correlation_strength": 0.85,
            "action": "Check cachemgr service status"
          }
        ]
      }
    }
  ],

  "anomaly_summary": {
    "anomalous_groups": ["FG4301", "FG6775"],
    "elevated_groups": ["FG9580"],
    "normal_groups": ["FG8834", "FG0960"],
    "new_patterns": ["FG7562"],
    "insufficient_data": ["FG5630"]
  },

  "correlation_matches": [
    {
      "correlation_id": "CORR001",
      "triggered": true,
      "trigger_group": "FG4301",
      "expected_effects": ["cachemgr failures"],
      "observed_effects": ["FG9580", "FG3740"],
      "verification": "correlation_confirmed"
    }
  ]
}
```

### Configuration File (config.json)

```json
{
  "version": "1.0",
  "knowledge_dir": "~/.log_parser",

  "baseline_settings": {
    "min_runs_for_baseline": 3,
    "anomaly_threshold_multiplier": 2.0,
    "max_history_per_pattern": 100
  },

  "correlation_settings": {
    "min_correlation_strength": 0.7,
    "max_cascade_delay_minutes": 30,
    "min_observations_for_correlation": 3
  },

  "service_criticality": {
    "tier_1": [
      "kubese-admission",
      "kube-apiserver",
      "etcd",
      "kube-controller-manager",
      "kube-scheduler"
    ],
    "tier_2": [
      "cachemgr",
      "apigwmgr",
      "sp-controller",
      "dg-manager",
      "topo-svc"
    ],
    "tier_3": [
      "bifrost",
      "csi",
      "cw-inventory",
      "cw-swim"
    ],
    "tier_4": ["*"]
  },

  "performance": {
    "enable_parallel_scoring": true,
    "parallel_threshold_groups": 50
  }
}
```

---

## Command-Line Interface

### Standard Usage

```bash
# Analyze logs with automatic baseline updates
python log_parser_v6.py /path/to/debug

# Custom knowledge directory
python log_parser_v6.py /path/to/debug --knowledge-dir /custom/path

# Dry run (analyze but don't update baseline)
python log_parser_v6.py /path/to/debug --no-update-baseline

# Reset baseline (start fresh)
python log_parser_v6.py /path/to/debug --reset-baseline

# Verbose logging for debugging
python log_parser_v6.py /path/to/debug --verbose
```

### Baseline Management

```bash
# View current baseline statistics
python log_parser_v6.py --show-baseline

# Export baseline to readable format
python log_parser_v6.py --export-baseline baseline_report.txt

# Validate baseline integrity
python log_parser_v6.py --validate-baseline
```

### Output Options

```bash
# Specify output file location
python log_parser_v6.py /path/to/debug --output /custom/output.json

# Pretty-print JSON output
python log_parser_v6.py /path/to/debug --pretty

# Generate additional summary report
python log_parser_v6.py /path/to/debug --summary-report summary.txt
```

---

## Error Handling & Performance

### Error Handling Strategy

**Graceful Degradation Hierarchy:**

| Component | Failure Mode | Fallback Behavior |
|-----------|--------------|-------------------|
| Core parsing (v5) | MUST succeed | Fail fast with error |
| Confidence scoring | Can fail | Default score = 50 |
| Impact assessment | Can fail | Mark as "unknown" |
| Baseline loading | Can fail | Run in first-run mode |
| Baseline saving | Can fail | Log warning, continue |
| Correlation discovery | Can fail | Skip correlation warnings |

**Baseline Corruption Recovery:**
```
1. Try to load baseline.json
2. If corrupted:
   - Check for baseline.json.backup
   - If backup exists: restore and warn user
   - If no backup: create new baseline (treat as first run)
3. Always create backup before updating
```

**Partial Analysis Results:**
```
If analysis fails mid-run:
  - Save partial results with "incomplete" flag
  - Don't update baseline (preserve consistency)
  - Log detailed error for debugging
  - Exit with non-zero code
```

### Performance Optimizations

**Memory Efficiency:**
- Current v5 handles ~95K logs comfortably
- For larger bundles (500K+ logs):
  - Stream parsing (process file-by-file)
  - Lazy context extraction (load on demand)
  - Limit baseline history (last 100 per pattern)

**Processing Speed Targets:**

| Operation | Time Budget | Notes |
|-----------|-------------|-------|
| Parsing (v5 logic) | 2-3s | Unchanged from v5 |
| Confidence scoring | <0.5s | Statistical calculations |
| Impact assessment | <0.5s | Lookup tables + simple math |
| Prediction detection | <1s | Pattern matching |
| Baseline update | <0.5s | JSON operations |
| Correlation discovery | <1s | Pairwise comparisons |
| **Total (95K logs)** | **5-10s** | End-to-end |

**Baseline Size Management:**
- 20 patterns × 100 runs ≈ 50KB (negligible)
- Limit occurrences_history to last 100 values
- Auto-compress old data (keep stats, drop raw history)
- After 1000 runs: baseline.json ≈ 200KB (very manageable)

**Parallel Processing:**
```python
Independent operations (can parallelize):
  - Confidence scoring per FailureGroup
  - Impact assessment per FailureGroup
  - Prediction detection per FailureGroup

Use multiprocessing.Pool for >50 failure groups
```

### Logging & User Feedback

**User-Facing Messages:**
```
ERROR: Cannot parse logs in /path/to/debug/logs
  → No .log files found
  → Check that directory contains log files

WARNING: Baseline file corrupted, using backup
  → Restored from: baseline.json.backup
  → Current baseline may be from previous run

INFO: First run detected - establishing baseline
  → No existing baseline found
  → Anomaly detection available after 3+ runs

SUCCESS: Analysis complete
  → Processed 95,762 logs → 21 failure groups
  → 3 anomalies detected, 2 correlations matched
  → Output: /path/to/debug/data/log_analysis_v6.json
```

**Debug Logging (--verbose):**
```
DEBUG: Loaded baseline with 47 patterns from 12 runs
DEBUG: Processing FG4301 (kubese-admission, 1367 occurrences)
DEBUG: Confidence score: 92 (breakdown: 95,90,85,80)
DEBUG: Impact score: 87 (tier=1, duration=78min, rate=17.5/min)
DEBUG: Anomaly detected: 1367 vs baseline max 1200 (anomalous)
DEBUG: Correlation CORR001 matched (strength: 0.85)
DEBUG: Updated baseline: 21 patterns (3 new, 18 updated)
DEBUG: Saved baseline to ~/.log_parser/baseline.json (backup created)
```

---

## Testing Strategy

### Unit Tests

**Confidence Scoring:**
- Known inputs → expected scores
- Edge cases: single error, 10K errors, irregular timing
- Score component validation (repetition, stability, specificity, impact)

**Impact Assessment:**
- Service tier mapping correctness
- Duration/density score calculations
- Blocked operation parsing
- Cascade risk evaluation

**Anomaly Detection:**
- Threshold boundary conditions (P75, 2×P75, max)
- Insufficient data handling (<3 runs)
- New pattern detection (not in baseline)

**Baseline Update:**
- Accumulation correctness (append to history)
- Stats recalculation (median, percentiles)
- New pattern addition
- Existing pattern updates

**Correlation Discovery:**
- Temporal relationship detection
- Cascade chain identification
- Correlation strength calculation

### Integration Tests

**Real Bundle Processing:**
- Process actual debug bundle (validate against v5)
- Verify all v5 fields preserved
- Verify new v6 fields populated correctly

**Multi-Run Baseline Accumulation:**
- Run 1: Establish baseline (first run mode)
- Run 2: Update baseline, no anomalies yet
- Run 3: Baseline available, anomaly detection active
- Run 10: Verify baseline growth, correlation discovery

**Anomaly Detection Accuracy:**
- Inject known anomalies (2× historical max)
- Verify correct classification
- Test edge cases (just above/below thresholds)

**Correlation Validation:**
- Process bundles with known cascading failures
- Verify correlation discovery
- Test correlation strength scoring

### Performance Tests

**Large Bundle Handling:**
- 500K logs → processing time <30s
- Memory usage < 2GB
- No memory leaks over multiple runs

**Baseline Scalability:**
- 1000 runs → baseline.json < 500KB
- Baseline load time < 100ms
- Update performance consistent

---

## Migration from v5

### Backward Compatibility

**v5 Output Preserved:**
- All existing v5 fields remain unchanged
- v6 adds new fields, doesn't modify existing ones
- Tools consuming v5 output continue working

**Migration Path:**
```bash
# Current v5 usage (unchanged)
python log_parser_v5.py /path/to/debug
→ Outputs: log_analysis_v5.json

# Upgrade to v6 (drop-in replacement)
python log_parser_v6.py /path/to/debug
→ Outputs: log_analysis_v6.json (superset of v5)
```

**First Run Behavior:**
- v6 detects no baseline exists
- Runs in "first run mode" (establishes baseline)
- Output includes all v6 fields but anomaly_status = "insufficient_data"
- Subsequent runs enable full anomaly detection

### Side-by-Side Comparison

**Run Both Versions:**
```bash
# Compare outputs
python log_parser_v5.py /path/to/debug
python log_parser_v6.py /path/to/debug --output log_analysis_v6_test.json

# Verify v5 fields identical
diff <(jq '.failure_groups[0] | del(.confidence_score, .impact_metrics, .anomaly_status, .predictions)' log_analysis_v6_test.json) \
     <(jq '.failure_groups[0]' log_analysis_v5.json)
```

---

## Implementation Plan

### Phase 1: Core Enhancement (Week 1)

**Tasks:**
1. Copy `log_parser_v5.py` → `log_parser_v6.py`
2. Add data classes for new fields (ConfidenceScore, ImpactMetrics, etc.)
3. Implement confidence scoring module
4. Implement impact assessment module
5. Update FailureGroup.to_dict() to include new fields
6. Unit tests for scoring modules
7. Integration test: verify v5 output preserved

**Deliverable:** v6 produces enhanced output, no baseline yet

### Phase 2: Baseline System (Week 1-2)

**Tasks:**
1. Design baseline.json schema
2. Implement baseline loading/saving
3. Implement pattern accumulation logic
4. Implement anomaly detection
5. Add backup/restore for baseline corruption
6. Unit tests for baseline operations
7. Integration test: multi-run baseline accumulation

**Deliverable:** Baseline learning and anomaly detection working

### Phase 3: Predictive Patterns (Week 2)

**Tasks:**
1. Implement error rate acceleration detector
2. Implement cascading failure detector
3. Implement resource exhaustion detector
4. Implement retry storm detector
5. Implement silent degradation detector
6. Unit tests for each detector
7. Integration test: known failure patterns detected

**Deliverable:** Predictive pattern detection complete

### Phase 4: Correlation Discovery (Week 2-3)

**Tasks:**
1. Design correlations.json schema
2. Implement temporal relationship detector
3. Implement threshold-based trigger detector
4. Implement cascade chain detector
5. Implement correlation strength scoring
6. Unit tests for correlation logic
7. Integration test: known correlations discovered

**Deliverable:** Correlation discovery working

### Phase 5: CLI & Error Handling (Week 3)

**Tasks:**
1. Implement command-line argument parsing
2. Implement --show-baseline, --reset-baseline flags
3. Implement graceful degradation for component failures
4. Implement baseline corruption recovery
5. Add user-facing error messages
6. Add debug logging (--verbose)
7. Integration test: error scenarios handled correctly

**Deliverable:** Production-ready CLI

### Phase 6: Performance & Documentation (Week 3-4)

**Tasks:**
1. Profile performance on large bundles
2. Implement parallel processing for scoring (if needed)
3. Optimize baseline update operations
4. Write user documentation
5. Write developer documentation
6. Create example outputs
7. Final integration testing on real bundles

**Deliverable:** Optimized, documented, production-ready

---

## Success Metrics

### Functional Metrics

- ✅ All v5 fields preserved in v6 output
- ✅ Confidence scores accurate (validated against manual assessment)
- ✅ Impact scores correlate with actual incident severity
- ✅ Anomaly detection: <5% false positives, <10% false negatives
- ✅ Correlation discovery: finds known cascading failures
- ✅ Baseline grows correctly over multiple runs

### Performance Metrics

- ✅ 95K logs processed in <10 seconds
- ✅ 500K logs processed in <30 seconds
- ✅ Baseline loading <100ms
- ✅ Memory usage <2GB for large bundles
- ✅ Baseline file size <500KB after 1000 runs

### Usability Metrics

- ✅ Single command execution (no multi-phase workflow)
- ✅ First run works without baseline
- ✅ Graceful degradation on errors
- ✅ Clear error messages for common issues
- ✅ Backward compatible with v5 consumers

---

## Future Enhancements (Post-v6)

### Potential v7 Features

**Statistical Improvements:**
- Seasonal pattern detection (deployment days vs. normal days)
- Time-series forecasting (predict future error rates)
- Clustering algorithm for similar failure patterns

**Correlation Enhancements:**
- Multi-hop cascade chains (A→B→C→D)
- Probabilistic correlation strength
- Root cause inference (deduplicate related failures)

**Baseline Sophistication:**
- Adaptive thresholds based on time of day/week
- Automatic outlier exclusion (robust statistics)
- Configurable retention policies (sliding window option)

**Integration Capabilities:**
- Export to time-series databases (InfluxDB, Prometheus)
- Alert webhooks for anomalies
- Slack/email notifications for critical issues

**Performance:**
- Distributed processing for multi-bundle batch analysis
- Incremental parsing (analyze logs as they're written)
- GPU acceleration for large-scale pattern matching

---

## Appendix A: Research References

**Industry Tool Analysis:**

1. **Ollama-based Log Analyzer** (prime-computing-lab/learn)
   - Inspiration: AI-enhanced solution recommendations
   - Adopted: Confidence scoring concept (statistical instead of LLM)
   - Rejected: LLM dependency (keeping it statistical/fast)

2. **STRESSED Security Analyzer** (dottxt-ai/demos/logs)
   - Inspiration: Chunked analysis, structured JSON schemas
   - Adopted: Confidence scores, structured output
   - Rejected: LLM-based reasoning (using statistical methods)

**Key Learnings:**
- Confidence scoring dramatically improves signal/noise ratio
- Structured schemas enable better tooling integration
- Statistical methods sufficient for most analysis (no LLM needed)
- Incremental processing scales better than batch

---

## Appendix B: Example Output Comparison

### v5 Output (Current)
```json
{
  "id": "FG4301",
  "service": "kubese-admission",
  "error_pattern": "failed_to_get_namespace",
  "occurrences": 1367,
  "time_window": {"start": "...", "end": "...", "duration_minutes": 78}
}
```

### v6 Output (Enhanced)
```json
{
  "id": "FG4301",
  "service": "kubese-admission",
  "error_pattern": "failed_to_get_namespace",
  "occurrences": 1367,
  "time_window": {"start": "...", "end": "...", "duration_minutes": 78},

  "confidence_score": 92,
  "impact_metrics": {"impact_score": 87, "service_tier": 1, "cascade_risk": "high"},
  "anomaly_status": {"classification": "anomalous", "severity": "critical"},
  "predictions": {
    "flags": [{"type": "error_rate_acceleration", "severity": "warning"}],
    "correlation_warnings": [{"correlation_id": "CORR001", "correlation_strength": 0.85}]
  }
}
```

**Value Add:** From "1367 errors" to "anomalous critical issue with cascade risk"

---

**End of Design Document**
