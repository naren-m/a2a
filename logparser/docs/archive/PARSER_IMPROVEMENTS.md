# Log Parser Improvements for Root Cause Analysis

## Current Gap: Missing CockroachDB Root Cause

**Real Issue**: CockroachDB took 20 minutes to start (15:50 - 16:10)
**Parser Output**: 887 "failure clusters", 90 "critical issues"
**Reality**: 1 root cause, 886 cascading symptoms

---

## Required Improvements

### 1. Temporal Correlation Analysis

**Add**: Time-window clustering to detect cascading failures

```python
def detect_cascading_failures(failures: List[Failure]) -> List[CascadeGroup]:
    """
    Group failures that occur in same time window (±5 min)
    High density of failures in narrow window = likely single root cause
    """
    windows = create_time_windows(failures, window_size=5*60)  # 5 min

    for window in windows:
        if window.failure_count > threshold:
            mark_as_cascade_candidate(window)

    return cascade_groups
```

### 2. Dependency Graph Construction

**Add**: Service dependency detection

```python
# Service dependency map
DEPENDENCIES = {
    "falcon": ["cockroachdb", "config-service"],
    "k8-api-server": ["etcd", "cockroachdb"],
    "admission-controller": ["k8-api-server", "cockroachdb"],
    "config-service": ["cockroachdb"]
}

def identify_root_cause(cascade: CascadeGroup) -> Optional[Service]:
    """
    Find service that:
    1. Other failing services depend on
    2. Has earliest failure timestamp
    3. Affects most downstream services
    """
    dependency_graph = build_graph(cascade.services)

    # Find nodes with highest out-degree (most dependents)
    critical_nodes = find_critical_nodes(dependency_graph)

    # Check which critical node failed first
    root = min(critical_nodes, key=lambda s: s.first_failure_time)

    return root
```

### 3. Database-Specific Detection

**Add**: Database availability checks

```python
DB_STARTUP_INDICATORS = [
    "waiting for database",
    "connection refused.*26257",  # CockroachDB port
    "connection refused.*5432",   # Postgres port
    "dial tcp.*database",
    "failed to connect to database",
    "database not ready"
]

def detect_db_unavailability(failures: List[Failure]) -> bool:
    """
    Check if failure pattern matches database startup delay:
    1. Many "connection refused" to DB ports
    2. Services waiting/retrying
    3. Failures resolve after time window
    """
    db_connection_failures = [
        f for f in failures
        if matches_any_pattern(f.message, DB_STARTUP_INDICATORS)
    ]

    if len(db_connection_failures) > threshold:
        return True

    # Check if failures have finite window (startup vs persistent issue)
    failure_window = last_failure_time - first_failure_time
    if failure_window < 30*60:  # Less than 30 minutes
        return True  # Likely startup delay

    return False
```

### 4. Failure Classification: Primary vs Secondary

**Add**: Classify failures as root cause vs symptom

```python
class FailureType(Enum):
    PRIMARY = "root_cause"          # The actual problem
    SECONDARY = "cascading_symptom" # Caused by primary failure
    INDEPENDENT = "unrelated"       # Separate issue

@dataclass
class EnhancedFailure(Failure):
    failure_type: FailureType
    caused_by: Optional[str] = None  # ID of primary failure
    affects: List[str] = []          # IDs of failures this causes

def classify_failures(failures: List[Failure]) -> List[EnhancedFailure]:
    """
    Classify failures using:
    1. Temporal correlation (same time window)
    2. Dependency relationships (what depends on what)
    3. Error message patterns (connection vs internal error)
    """
    enhanced = []

    for failure in failures:
        if is_infrastructure_service(failure.service):
            # Infrastructure failures are likely primary
            failure.failure_type = FailureType.PRIMARY
        elif has_dependency_on_failed_service(failure):
            # This service depends on something that failed
            failure.failure_type = FailureType.SECONDARY
            failure.caused_by = find_root_cause(failure)
        else:
            failure.failure_type = FailureType.INDEPENDENT

    return enhanced
```

### 5. Enhanced Reporting

**Add**: Root Cause section in report

```markdown
## ROOT CAUSE ANALYSIS

### PRIMARY FAILURE: CockroachDB Startup Delay
**Service**: infra-postgres (CockroachDB)
**Issue**: Database took 20 minutes to become ready
**Time Window**: 15:50:32 - 16:10:00 (19m 28s)
**Impact**: System-wide cascading failures

### CASCADING FAILURES (886 symptoms)

All failures during 15:50-16:10 window were caused by database unavailability:

1. **Node Registration** (492 occurrences)
   - Service: falcon
   - Reason: Cannot write to database
   - Error: "failed to register node"

2. **API Access** (42 occurrences)
   - Service: k8-api-server
   - Reason: Cannot access backend storage
   - Error: "unable to retrieve server APIs"

3. **Config Retrieval** (528 occurrences)
   - Service: config-service
   - Reason: Cannot query database
   - Error: "failed to get node config"

### RESOLUTION
Database became available at ~16:10, all cascading failures ceased.

### RECOMMENDATION
**NOT A BUG** - This is expected behavior during database startup.
**Action**: Reduce CockroachDB startup time or implement better retry backoff in dependent services.
```

---

## Implementation Priority

### Phase 1: Quick Wins (1-2 days)
1. ✅ Add temporal correlation grouping
2. ✅ Detect database connection failures
3. ✅ Report cascading vs independent failures

### Phase 2: Advanced (3-5 days)
4. ✅ Build dependency graph from service configs
5. ✅ Root cause identification algorithm
6. ✅ Enhanced reporting with cascade visualization

### Phase 3: Intelligence (1-2 weeks)
7. ✅ ML-based pattern recognition for known failure modes
8. ✅ Automatic dependency discovery from logs
9. ✅ Predictive analysis (startup delay detection)

---

## Expected Outcome

### Before (Current):
```
Total failures: 5,195
Failure clusters: 887
Critical issues: 90
→ Analyst must manually correlate 887 failures
```

### After (With Improvements):
```
ROOT CAUSE: 1 (CockroachDB startup delay)
Cascading symptoms: 886
Independent issues: 0
Critical issues requiring action: 1
→ Analyst immediately sees: "Database slow start caused everything"
```

---

## Testing Strategy

1. **Use this debug bundle as golden test case**
   - Known root cause: CockroachDB startup delay
   - Parser should identify this automatically

2. **Synthetic test cases**
   - Simulate various root causes (network, disk, etc.)
   - Verify parser correctly identifies root vs symptoms

3. **Real-world validation**
   - Run on 10+ production debug bundles
   - Validate root cause identification accuracy
