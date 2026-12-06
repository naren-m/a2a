# Log Parser v6 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Extend log_parser_v5.py with confidence scoring, impact assessment, predictive patterns, baseline learning, and correlation discovery for intelligent log analysis with incremental learning.

**Architecture:** Single-pass incremental learning. Each run analyzes logs using proven v5 logic, enhances failure groups with statistical scoring, compares against historical baseline, discovers correlations, and updates persistent knowledge base (~/.log_parser/baseline.json, correlations.json).

**Tech Stack:** Python 3.8+, dataclasses, statistics module, JSON for persistence, pytest for testing.

---

## Phase 1: Foundation & Data Structures

### Task 1: Project Setup

**Files:**
- Create: `tests/test_confidence_scorer.py`
- Create: `tests/test_impact_assessor.py`
- Create: `tests/test_baseline_manager.py`
- Create: `tests/conftest.py`
- Create: `.gitignore` (if not exists)

**Step 1: Create test directory structure**

```bash
mkdir -p tests
touch tests/__init__.py
touch tests/conftest.py
```

**Step 2: Create .gitignore**

```
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
*.egg-info/
dist/
build/

# Testing
.pytest_cache/
.coverage
htmlcov/

# IDE
.vscode/
.idea/
*.swp

# Knowledge base (user-specific)
.log_parser/
```

**Step 3: Create pytest configuration in conftest.py**

```python
import pytest
from pathlib import Path
from datetime import datetime
from log_parser_v5 import LogEntry, FailureGroup, LogCategory

@pytest.fixture
def sample_log_entry():
    """Sample LogEntry for testing."""
    return LogEntry(
        timestamp=datetime(2025, 9, 17, 15, 53, 37),
        level="ERROR",
        message="failed to get namespace",
        service="kubese-admission",
        file_path="logs/k8/admission/kubese-admission.log",
        category=LogCategory.K8S,
        raw_line='{"level":"error","message":"failed to get namespace"}',
        source_file="resource.go",
        source_line=835
    )

@pytest.fixture
def sample_failure_group(sample_log_entry):
    """Sample FailureGroup for testing."""
    return FailureGroup(
        id="FG4301",
        service="kubese-admission",
        error_pattern="failed_to_get_namespace",
        time_window_start=datetime(2025, 9, 17, 15, 53, 37),
        time_window_end=datetime(2025, 9, 17, 17, 12, 35),
        occurrences=1367,
        category=LogCategory.K8S,
        all_occurrences=[sample_log_entry],
        code_locations=[{"file": "resource.go", "line": 835}]
    )
```

**Step 4: Commit**

```bash
git add tests/ .gitignore
git commit -m "feat: add test infrastructure and fixtures

- Create tests directory with pytest configuration
- Add conftest.py with sample fixtures
- Add .gitignore for Python project

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

### Task 2: Enhanced Data Classes

**Files:**
- Create: `log_parser_v6.py` (copy from v5)
- Modify: `log_parser_v6.py:92-110` (FailureGroup.to_dict)

**Step 1: Copy v5 to v6**

```bash
cp log_parser_v5.py log_parser_v6.py
```

**Step 2: Add new data classes after existing ones (after line 110)**

```python
@dataclass
class ConfidenceBreakdown:
    """Breakdown of confidence score components."""
    repetition_consistency: float  # 0-100
    signature_stability: float     # 0-100
    code_specificity: float        # 0-100
    service_impact: float          # 0-100

    def to_dict(self) -> Dict:
        return {
            'repetition_consistency': round(self.repetition_consistency, 1),
            'signature_stability': round(self.signature_stability, 1),
            'code_specificity': round(self.code_specificity, 1),
            'service_impact': round(self.service_impact, 1)
        }


@dataclass
class ImpactMetrics:
    """Impact assessment beyond occurrence counts."""
    impact_score: float              # 0-100
    duration_minutes: int
    error_rate_per_min: float
    service_tier: int                # 1-4 (1=critical, 4=low)
    blocked_operations: List[str] = field(default_factory=list)
    cascade_risk: str = "unknown"   # low|medium|high|unknown

    def to_dict(self) -> Dict:
        return {
            'impact_score': round(self.impact_score, 1),
            'duration_minutes': self.duration_minutes,
            'error_rate_per_min': round(self.error_rate_per_min, 2),
            'service_tier': self.service_tier,
            'blocked_operations': self.blocked_operations,
            'cascade_risk': self.cascade_risk
        }


@dataclass
class PredictionFlag:
    """Individual prediction warning."""
    type: str           # error_rate_acceleration|cascading_failure|etc
    severity: str       # warning|critical
    confidence: float   # 0-100
    message: str
    time_window: Optional[str] = None
    affected_services: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        result = {
            'type': self.type,
            'severity': self.severity,
            'confidence': round(self.confidence, 1),
            'message': self.message
        }
        if self.time_window:
            result['time_window'] = self.time_window
        if self.affected_services:
            result['affected_services'] = self.affected_services
        return result


@dataclass
class CorrelationWarning:
    """Warning about known correlation pattern."""
    correlation_id: str
    message: str
    correlation_strength: float  # 0-1
    action: Optional[str] = None

    def to_dict(self) -> Dict:
        result = {
            'correlation_id': self.correlation_id,
            'message': self.message,
            'correlation_strength': round(self.correlation_strength, 2)
        }
        if self.action:
            result['action'] = self.action
        return result


@dataclass
class Predictions:
    """All predictions for a failure group."""
    flags: List[PredictionFlag] = field(default_factory=list)
    correlation_warnings: List[CorrelationWarning] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            'flags': [f.to_dict() for f in self.flags],
            'correlation_warnings': [w.to_dict() for w in self.correlation_warnings]
        }


@dataclass
class AnomalyStatus:
    """Anomaly detection results."""
    classification: str  # normal|elevated|high|anomalous|insufficient_data
    baseline_comparison: Optional[Dict] = None
    severity: str = "unknown"  # low|medium|high|critical|unknown
    message: str = ""

    def to_dict(self) -> Dict:
        result = {
            'classification': self.classification,
            'severity': self.severity
        }
        if self.baseline_comparison:
            result['baseline_comparison'] = self.baseline_comparison
        if self.message:
            result['message'] = self.message
        return result
```

**Step 3: Update FailureGroup dataclass (add optional fields after line 90)**

```python
@dataclass
class FailureGroup:
    """Group of related failures with full context."""
    id: str
    service: str
    error_pattern: str
    time_window_start: datetime
    time_window_end: datetime
    occurrences: int
    category: LogCategory

    # Enhanced tracking (v5)
    all_occurrences: List[LogEntry] = field(default_factory=list)
    sample_with_context: List[ErrorContext] = field(default_factory=list)
    code_locations: List[Dict] = field(default_factory=list)

    # New v6 enhancements
    confidence_score: Optional[float] = None
    confidence_breakdown: Optional[ConfidenceBreakdown] = None
    impact_metrics: Optional[ImpactMetrics] = None
    anomaly_status: Optional[AnomalyStatus] = None
    predictions: Optional[Predictions] = None
```

**Step 4: Update FailureGroup.to_dict() method**

```python
    def to_dict(self) -> Dict:
        """Convert to JSON-serializable dict."""
        result = {
            'id': self.id,
            'service': self.service,
            'error_pattern': self.error_pattern,
            'category': self.category.value,
            'occurrences': self.occurrences,
            'time_window': {
                'start': self.time_window_start.isoformat(),
                'end': self.time_window_end.isoformat(),
                'duration_minutes': int((self.time_window_end - self.time_window_start).total_seconds() / 60),
            },
            'sample_errors_with_context': [
                ctx.to_dict() for ctx in self.sample_with_context[:5]
            ],
            'code_locations': self.code_locations,
        }

        # Add v6 enhancements if present
        if self.confidence_score is not None:
            result['confidence_score'] = round(self.confidence_score, 1)
        if self.confidence_breakdown:
            result['confidence_breakdown'] = self.confidence_breakdown.to_dict()
        if self.impact_metrics:
            result['impact_metrics'] = self.impact_metrics.to_dict()
        if self.anomaly_status:
            result['anomaly_status'] = self.anomaly_status.to_dict()
        if self.predictions:
            result['predictions'] = self.predictions.to_dict()

        return result
```

**Step 5: Commit**

```bash
git add log_parser_v6.py
git commit -m "feat: add v6 data structures for enhancements

- Copy log_parser_v5.py to v6
- Add ConfidenceBreakdown, ImpactMetrics, PredictionFlag classes
- Add AnomalyStatus, CorrelationWarning, Predictions classes
- Extend FailureGroup with optional v6 enhancement fields
- Update to_dict() to include new fields when present

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Phase 2: Confidence Scoring Module

### Task 3: Confidence Scoring - Repetition Consistency

**Files:**
- Create: `tests/test_confidence_scorer.py`
- Create: `confidence_scorer.py`

**Step 1: Write failing test for repetition consistency**

```python
# tests/test_confidence_scorer.py
import pytest
from datetime import datetime, timedelta
from confidence_scorer import ConfidenceScorer
from log_parser_v6 import LogEntry, FailureGroup, LogCategory


def test_repetition_consistency_high():
    """Regular interval errors should score high."""
    # Create entries at 3-second intervals
    entries = []
    start_time = datetime(2025, 9, 17, 15, 53, 0)
    for i in range(20):
        entries.append(LogEntry(
            timestamp=start_time + timedelta(seconds=i*3),
            level="ERROR",
            message="connection refused",
            service="test-service",
            file_path="logs/test.log",
            category=LogCategory.APP,
            raw_line="error line"
        ))

    failure_group = FailureGroup(
        id="TEST001",
        service="test-service",
        error_pattern="connection_refused",
        time_window_start=start_time,
        time_window_end=start_time + timedelta(seconds=60),
        occurrences=20,
        category=LogCategory.APP,
        all_occurrences=entries
    )

    scorer = ConfidenceScorer()
    score = scorer.score_repetition_consistency(failure_group)

    # Regular intervals = high score (>80)
    assert score > 80


def test_repetition_consistency_low():
    """Random sporadic errors should score low."""
    entries = []
    start_time = datetime(2025, 9, 17, 15, 53, 0)
    # Irregular intervals: 1s, 30s, 5s, 60s, 2s
    intervals = [1, 30, 5, 60, 2, 45, 3, 70, 10, 80]
    current_time = start_time
    for interval in intervals:
        current_time += timedelta(seconds=interval)
        entries.append(LogEntry(
            timestamp=current_time,
            level="ERROR",
            message="random error",
            service="test-service",
            file_path="logs/test.log",
            category=LogCategory.APP,
            raw_line="error line"
        ))

    failure_group = FailureGroup(
        id="TEST002",
        service="test-service",
        error_pattern="random_error",
        time_window_start=start_time,
        time_window_end=current_time,
        occurrences=len(entries),
        category=LogCategory.APP,
        all_occurrences=entries
    )

    scorer = ConfidenceScorer()
    score = scorer.score_repetition_consistency(failure_group)

    # Irregular intervals = low score (<50)
    assert score < 50
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_confidence_scorer.py::test_repetition_consistency_high -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'confidence_scorer'"

**Step 3: Write minimal implementation**

```python
# confidence_scorer.py
"""Confidence scoring module for log analysis."""

import statistics
from typing import List
from datetime import timedelta
from log_parser_v6 import FailureGroup, ConfidenceBreakdown


class ConfidenceScorer:
    """Calculate confidence scores for failure groups."""

    def score_repetition_consistency(self, failure_group: FailureGroup) -> float:
        """
        Score based on time interval consistency between errors.
        High score: Regular intervals or consistent bursts
        Low score: Sporadic, random distribution

        Returns: 0-100 score
        """
        entries = [e for e in failure_group.all_occurrences if e.timestamp]

        if len(entries) < 2:
            return 50.0  # Not enough data, neutral score

        # Sort by timestamp
        sorted_entries = sorted(entries, key=lambda e: e.timestamp)

        # Calculate intervals between consecutive errors
        intervals = []
        for i in range(len(sorted_entries) - 1):
            interval = (sorted_entries[i + 1].timestamp - sorted_entries[i].timestamp).total_seconds()
            intervals.append(interval)

        if not intervals:
            return 50.0

        # Calculate coefficient of variation (CV) = std_dev / mean
        # Low CV = consistent intervals = high confidence
        mean_interval = statistics.mean(intervals)
        if mean_interval == 0:
            return 50.0

        stdev_interval = statistics.stdev(intervals) if len(intervals) > 1 else 0
        cv = stdev_interval / mean_interval

        # Convert CV to confidence score (0-100)
        # CV close to 0 = very consistent = score near 100
        # CV > 1 = very inconsistent = score near 0
        if cv < 0.1:
            score = 100.0
        elif cv < 0.3:
            score = 90.0
        elif cv < 0.5:
            score = 75.0
        elif cv < 0.8:
            score = 60.0
        elif cv < 1.2:
            score = 40.0
        else:
            score = max(0.0, 30.0 - (cv - 1.2) * 10)

        return min(100.0, max(0.0, score))

    def score_confidence(self, failure_group: FailureGroup) -> tuple[float, ConfidenceBreakdown]:
        """
        Calculate overall confidence score with breakdown.
        Returns: (total_score, breakdown)
        """
        # For now, just return repetition score
        # Will add other components in next tasks
        repetition = self.score_repetition_consistency(failure_group)

        breakdown = ConfidenceBreakdown(
            repetition_consistency=repetition,
            signature_stability=50.0,  # Placeholder
            code_specificity=50.0,     # Placeholder
            service_impact=50.0        # Placeholder
        )

        # Weighted average (40% repetition for now, rest placeholders)
        total = repetition * 0.4 + 50.0 * 0.6

        return total, breakdown
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_confidence_scorer.py -v`
Expected: PASS (2 tests)

**Step 5: Commit**

```bash
git add confidence_scorer.py tests/test_confidence_scorer.py
git commit -m "feat: add repetition consistency scoring

- Implement coefficient of variation algorithm
- Score based on time interval consistency
- High CV (irregular) = low score, Low CV (regular) = high score
- Add comprehensive tests for regular and sporadic patterns

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

### Task 4: Confidence Scoring - Signature Stability

**Files:**
- Modify: `tests/test_confidence_scorer.py`
- Modify: `confidence_scorer.py`

**Step 1: Write failing test for signature stability**

```python
# Add to tests/test_confidence_scorer.py

def test_signature_stability_high():
    """Identical error messages should score high."""
    entries = []
    start_time = datetime(2025, 9, 17, 15, 53, 0)
    # All identical messages
    for i in range(10):
        entries.append(LogEntry(
            timestamp=start_time + timedelta(seconds=i*5),
            level="ERROR",
            message="failed to get API group resources: connection refused",
            service="test-service",
            file_path="logs/test.log",
            category=LogCategory.APP,
            raw_line="error line"
        ))

    failure_group = FailureGroup(
        id="TEST003",
        service="test-service",
        error_pattern="api_access_failed",
        time_window_start=start_time,
        time_window_end=start_time + timedelta(seconds=50),
        occurrences=10,
        category=LogCategory.APP,
        all_occurrences=entries
    )

    scorer = ConfidenceScorer()
    score = scorer.score_signature_stability(failure_group)

    # Identical messages = high score (>90)
    assert score > 90


def test_signature_stability_low():
    """Varying error messages should score low."""
    entries = []
    start_time = datetime(2025, 9, 17, 15, 53, 0)
    messages = [
        "connection timeout after 30s",
        "connection refused on port 443",
        "network unreachable",
        "host not found",
        "SSL handshake failed",
        "connection reset by peer",
        "socket closed unexpectedly",
        "DNS resolution failed",
        "gateway timeout",
        "service unavailable"
    ]
    for i, msg in enumerate(messages):
        entries.append(LogEntry(
            timestamp=start_time + timedelta(seconds=i*5),
            level="ERROR",
            message=msg,
            service="test-service",
            file_path="logs/test.log",
            category=LogCategory.APP,
            raw_line="error line"
        ))

    failure_group = FailureGroup(
        id="TEST004",
        service="test-service",
        error_pattern="network_error",
        time_window_start=start_time,
        time_window_end=start_time + timedelta(seconds=50),
        occurrences=10,
        category=LogCategory.APP,
        all_occurrences=entries
    )

    scorer = ConfidenceScorer()
    score = scorer.score_signature_stability(failure_group)

    # Varying messages = low score (<40)
    assert score < 40
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_confidence_scorer.py::test_signature_stability_high -v`
Expected: FAIL with "AttributeError: 'ConfidenceScorer' object has no attribute 'score_signature_stability'"

**Step 3: Add signature stability implementation**

```python
# Add to confidence_scorer.py

    def score_signature_stability(self, failure_group: FailureGroup) -> float:
        """
        Score based on similarity of error message signatures.
        High score: All errors have identical/very similar signatures
        Low score: Wide variation in error messages

        Returns: 0-100 score
        """
        if failure_group.occurrences < 2:
            return 50.0  # Not enough data

        # Sample up to 20 messages (performance optimization)
        entries = failure_group.all_occurrences[:20]
        messages = [e.message for e in entries]

        if not messages:
            return 50.0

        # Use simple Levenshtein-like similarity
        # Compare each pair and calculate average similarity
        total_comparisons = 0
        total_similarity = 0.0

        for i in range(len(messages)):
            for j in range(i + 1, len(messages)):
                similarity = self._calculate_similarity(messages[i], messages[j])
                total_similarity += similarity
                total_comparisons += 1

        if total_comparisons == 0:
            return 100.0  # Single message = perfectly stable

        avg_similarity = total_similarity / total_comparisons

        # Convert similarity (0-1) to score (0-100)
        score = avg_similarity * 100

        return min(100.0, max(0.0, score))

    def _calculate_similarity(self, str1: str, str2: str) -> float:
        """
        Calculate similarity between two strings (0-1).
        Uses simple ratio of matching characters.
        """
        if str1 == str2:
            return 1.0

        # Normalize: lowercase, remove extra spaces
        s1 = ' '.join(str1.lower().split())
        s2 = ' '.join(str2.lower().split())

        if not s1 or not s2:
            return 0.0

        # Simple character-level matching
        matches = sum(c1 == c2 for c1, c2 in zip(s1, s2))
        max_len = max(len(s1), len(s2))

        # Also check for substring containment
        if s1 in s2 or s2 in s1:
            return 0.9  # Very similar if one contains the other

        ratio = matches / max_len
        return ratio
```

**Step 4: Update score_confidence method**

```python
# Update score_confidence in confidence_scorer.py

    def score_confidence(self, failure_group: FailureGroup) -> tuple[float, ConfidenceBreakdown]:
        """
        Calculate overall confidence score with breakdown.
        Returns: (total_score, breakdown)
        """
        repetition = self.score_repetition_consistency(failure_group)
        signature = self.score_signature_stability(failure_group)

        breakdown = ConfidenceBreakdown(
            repetition_consistency=repetition,
            signature_stability=signature,
            code_specificity=50.0,     # Placeholder
            service_impact=50.0        # Placeholder
        )

        # Weighted average (40% repetition, 30% signature, 30% placeholders)
        total = (
            repetition * 0.4 +
            signature * 0.3 +
            50.0 * 0.3
        )

        return total, breakdown
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/test_confidence_scorer.py -v`
Expected: PASS (4 tests)

**Step 6: Commit**

```bash
git add confidence_scorer.py tests/test_confidence_scorer.py
git commit -m "feat: add signature stability scoring

- Implement string similarity algorithm
- Score based on error message consistency
- High similarity = high score, high variation = low score
- Sample up to 20 messages for performance
- Update weighted confidence calculation (40% repetition, 30% signature)

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

### Task 5: Confidence Scoring - Code Specificity & Service Impact

**Files:**
- Modify: `tests/test_confidence_scorer.py`
- Modify: `confidence_scorer.py`

**Step 1: Write failing tests for code specificity and service impact**

```python
# Add to tests/test_confidence_scorer.py

def test_code_specificity_high():
    """Specific code locations should score high."""
    failure_group = FailureGroup(
        id="TEST005",
        service="test-service",
        error_pattern="test_error",
        time_window_start=datetime.now(),
        time_window_end=datetime.now(),
        occurrences=100,
        category=LogCategory.APP,
        code_locations=[
            {"file": "resource.go", "line": 835},  # All point to same location
            {"file": "resource.go", "line": 835},
            {"file": "resource.go", "line": 835}
        ]
    )

    scorer = ConfidenceScorer()
    score = scorer.score_code_specificity(failure_group)

    # Single location for many errors = high specificity (>85)
    assert score > 85


def test_code_specificity_low():
    """Generic/missing code locations should score low."""
    failure_group = FailureGroup(
        id="TEST006",
        service="test-service",
        error_pattern="test_error",
        time_window_start=datetime.now(),
        time_window_end=datetime.now(),
        occurrences=10,
        category=LogCategory.APP,
        code_locations=[]  # No code hints
    )

    scorer = ConfidenceScorer()
    score = scorer.score_code_specificity(failure_group)

    # No code locations = low specificity (<30)
    assert score < 30


def test_service_impact_tier1():
    """Critical K8s services should score high."""
    failure_group = FailureGroup(
        id="TEST007",
        service="kubese-admission",  # Tier 1 critical service
        error_pattern="test_error",
        time_window_start=datetime.now(),
        time_window_end=datetime.now(),
        occurrences=10,
        category=LogCategory.K8S
    )

    scorer = ConfidenceScorer()
    score = scorer.score_service_impact(failure_group)

    # Tier 1 service = high impact (>85)
    assert score > 85


def test_service_impact_tier4():
    """Low-priority services should score low."""
    failure_group = FailureGroup(
        id="TEST008",
        service="debug-logger",  # Tier 4 low priority
        error_pattern="test_error",
        time_window_start=datetime.now(),
        time_window_end=datetime.now(),
        occurrences=10,
        category=LogCategory.APP
    )

    scorer = ConfidenceScorer()
    score = scorer.score_service_impact(failure_group)

    # Tier 4 service = low impact (<40)
    assert score < 40
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_confidence_scorer.py::test_code_specificity_high -v`
Expected: FAIL

**Step 3: Add implementations**

```python
# Add to confidence_scorer.py (after __init__ or as class variable)

    # Service criticality tiers (loaded from config, hardcoded for now)
    TIER_1_SERVICES = {
        'kubese-admission', 'kube-apiserver', 'etcd',
        'kube-controller-manager', 'kube-scheduler'
    }

    TIER_2_SERVICES = {
        'cachemgr', 'apigwmgr', 'sp-controller',
        'dg-manager', 'topo-svc'
    }

    TIER_3_SERVICES = {
        'bifrost', 'csi', 'cw-inventory', 'cw-swim'
    }

    def score_code_specificity(self, failure_group: FailureGroup) -> float:
        """
        Score based on code location specificity.
        High score: Errors point to specific file:line locations
        Low score: Generic errors with no code hints

        Returns: 0-100 score
        """
        if not failure_group.code_locations:
            return 20.0  # No code hints = low specificity

        # Calculate unique locations vs total occurrences
        unique_locations = len(set(
            (loc['file'], loc['line'])
            for loc in failure_group.code_locations
        ))

        total_occurrences = failure_group.occurrences

        # Specificity = how concentrated errors are in few locations
        # 1 location for 1000 errors = very specific
        # 100 locations for 100 errors = not specific

        if unique_locations == 1:
            return 95.0  # Single location = very specific

        concentration = unique_locations / total_occurrences

        if concentration < 0.01:  # <1% unique locations
            score = 90.0
        elif concentration < 0.05:  # <5%
            score = 80.0
        elif concentration < 0.1:   # <10%
            score = 70.0
        elif concentration < 0.2:   # <20%
            score = 60.0
        else:
            score = max(30.0, 50.0 - (concentration * 50))

        return min(100.0, max(0.0, score))

    def score_service_impact(self, failure_group: FailureGroup) -> float:
        """
        Score based on service criticality.
        High score: Critical K8s components
        Low score: Low-priority services

        Returns: 0-100 score
        """
        service = failure_group.service.lower()

        # Check tier membership
        if service in self.TIER_1_SERVICES:
            return 95.0
        elif service in self.TIER_2_SERVICES:
            return 75.0
        elif service in self.TIER_3_SERVICES:
            return 55.0
        else:
            # Tier 4 (unknown) - check category as fallback
            if failure_group.category == LogCategory.K8S:
                return 60.0  # Unknown K8s service = medium-high
            elif failure_group.category == LogCategory.INFRA:
                return 45.0  # Unknown infra = medium
            else:
                return 30.0  # Unknown app = low
```

**Step 4: Update score_confidence to use all components**

```python
# Update score_confidence in confidence_scorer.py

    def score_confidence(self, failure_group: FailureGroup) -> tuple[float, ConfidenceBreakdown]:
        """
        Calculate overall confidence score with breakdown.

        Weights:
        - Repetition consistency: 40%
        - Signature stability: 30%
        - Code specificity: 20%
        - Service impact: 10%

        Returns: (total_score, breakdown)
        """
        repetition = self.score_repetition_consistency(failure_group)
        signature = self.score_signature_stability(failure_group)
        code_spec = self.score_code_specificity(failure_group)
        service_imp = self.score_service_impact(failure_group)

        breakdown = ConfidenceBreakdown(
            repetition_consistency=repetition,
            signature_stability=signature,
            code_specificity=code_spec,
            service_impact=service_imp
        )

        # Weighted average
        total = (
            repetition * 0.4 +
            signature * 0.3 +
            code_spec * 0.2 +
            service_imp * 0.1
        )

        return total, breakdown
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/test_confidence_scorer.py -v`
Expected: PASS (8 tests)

**Step 6: Commit**

```bash
git add confidence_scorer.py tests/test_confidence_scorer.py
git commit -m "feat: complete confidence scoring system

- Add code specificity scoring (concentration of unique locations)
- Add service impact scoring (tier-based criticality)
- Complete weighted confidence calculation (40/30/20/10)
- Support Tier 1-4 service classification
- All 4 confidence components implemented and tested

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Phase 3: Impact Assessment Module

### Task 6: Impact Assessment - Duration & Density Scoring

**Files:**
- Create: `tests/test_impact_assessor.py`
- Create: `impact_assessor.py`

**Step 1: Write failing tests**

```python
# tests/test_impact_assessor.py
import pytest
from datetime import datetime, timedelta
from impact_assessor import ImpactAssessor
from log_parser_v6 import FailureGroup, LogCategory


def test_duration_score_chronic():
    """Errors lasting >60 min should score high."""
    failure_group = FailureGroup(
        id="TEST001",
        service="test-service",
        error_pattern="test_error",
        time_window_start=datetime(2025, 9, 17, 15, 0, 0),
        time_window_end=datetime(2025, 9, 17, 17, 30, 0),  # 150 minutes
        occurrences=100,
        category=LogCategory.APP
    )

    assessor = ImpactAssessor()
    score = assessor.score_duration(failure_group)

    # >60 min = chronic = high score (>80)
    assert score > 80


def test_duration_score_transient():
    """Errors lasting <5 min should score low."""
    failure_group = FailureGroup(
        id="TEST002",
        service="test-service",
        error_pattern="test_error",
        time_window_start=datetime(2025, 9, 17, 15, 0, 0),
        time_window_end=datetime(2025, 9, 17, 15, 2, 0),  # 2 minutes
        occurrences=10,
        category=LogCategory.APP
    )

    assessor = ImpactAssessor()
    score = assessor.score_duration(failure_group)

    # <5 min = transient = low score (<40)
    assert score < 40


def test_density_score_flooding():
    """High error rate (>10/min) should score high."""
    failure_group = FailureGroup(
        id="TEST003",
        service="test-service",
        error_pattern="test_error",
        time_window_start=datetime(2025, 9, 17, 15, 0, 0),
        time_window_end=datetime(2025, 9, 17, 15, 5, 0),  # 5 minutes
        occurrences=100,  # 20 errors/min
        category=LogCategory.APP
    )

    assessor = ImpactAssessor()
    score = assessor.score_density(failure_group)

    # >10/min = flooding = high score (>85)
    assert score > 85


def test_density_score_sporadic():
    """Low error rate (<1/min) should score low."""
    failure_group = FailureGroup(
        id="TEST004",
        service="test-service",
        error_pattern="test_error",
        time_window_start=datetime(2025, 9, 17, 15, 0, 0),
        time_window_end=datetime(2025, 9, 17, 16, 0, 0),  # 60 minutes
        occurrences=30,  # 0.5 errors/min
        category=LogCategory.APP
    )

    assessor = ImpactAssessor()
    score = assessor.score_density(failure_group)

    # <1/min = sporadic = low score (<35)
    assert score < 35
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_impact_assessor.py::test_duration_score_chronic -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'impact_assessor'"

**Step 3: Write implementation**

```python
# impact_assessor.py
"""Impact assessment module for log analysis."""

from typing import List, Tuple
from log_parser_v6 import FailureGroup, ImpactMetrics, LogCategory


class ImpactAssessor:
    """Assess business/system impact of failure groups."""

    # Service criticality tiers (same as ConfidenceScorer)
    TIER_1_SERVICES = {
        'kubese-admission', 'kube-apiserver', 'etcd',
        'kube-controller-manager', 'kube-scheduler'
    }

    TIER_2_SERVICES = {
        'cachemgr', 'apigwmgr', 'sp-controller',
        'dg-manager', 'topo-svc'
    }

    TIER_3_SERVICES = {
        'bifrost', 'csi', 'cw-inventory', 'cw-swim'
    }

    def score_duration(self, failure_group: FailureGroup) -> float:
        """
        Score based on how long the problem persisted.
        <5 min = transient (low)
        5-60 min = sustained (medium)
        >60 min = chronic (high)

        Returns: 0-100 score
        """
        duration_seconds = (
            failure_group.time_window_end - failure_group.time_window_start
        ).total_seconds()
        duration_minutes = duration_seconds / 60

        if duration_minutes < 5:
            return 30.0
        elif duration_minutes < 15:
            return 50.0
        elif duration_minutes < 30:
            return 65.0
        elif duration_minutes < 60:
            return 75.0
        else:
            # Scale up for very long durations
            score = min(95.0, 80.0 + (duration_minutes - 60) / 10)
            return score

    def score_density(self, failure_group: FailureGroup) -> float:
        """
        Score based on error rate (errors per minute).
        <1/min = sporadic (low)
        1-10/min = moderate (medium)
        >10/min = flooding (high)

        Returns: 0-100 score
        """
        duration_seconds = (
            failure_group.time_window_end - failure_group.time_window_start
        ).total_seconds()

        if duration_seconds == 0:
            return 50.0  # Single instant burst

        duration_minutes = duration_seconds / 60
        error_rate = failure_group.occurrences / duration_minutes

        if error_rate < 0.5:
            return 25.0
        elif error_rate < 1:
            return 35.0
        elif error_rate < 2:
            return 50.0
        elif error_rate < 5:
            return 65.0
        elif error_rate < 10:
            return 80.0
        else:
            # Very high rate
            score = min(98.0, 85.0 + (error_rate - 10) / 2)
            return score

    def get_service_tier(self, failure_group: FailureGroup) -> int:
        """
        Determine service criticality tier (1-4).
        1 = Critical, 2 = High, 3 = Medium, 4 = Low
        """
        service = failure_group.service.lower()

        if service in self.TIER_1_SERVICES:
            return 1
        elif service in self.TIER_2_SERVICES:
            return 2
        elif service in self.TIER_3_SERVICES:
            return 3
        else:
            return 4

    def assess_impact(self, failure_group: FailureGroup) -> ImpactMetrics:
        """
        Calculate overall impact metrics.
        Returns: ImpactMetrics object
        """
        duration_score = self.score_duration(failure_group)
        density_score = self.score_density(failure_group)
        service_tier = self.get_service_tier(failure_group)

        # Calculate duration in minutes
        duration_minutes = int(
            (failure_group.time_window_end - failure_group.time_window_start).total_seconds() / 60
        )

        # Calculate error rate
        if duration_minutes > 0:
            error_rate = failure_group.occurrences / duration_minutes
        else:
            error_rate = failure_group.occurrences

        # Placeholder values for now
        blocked_operations = []
        cascade_risk = "unknown"

        # Calculate impact score (will add more factors later)
        # Current: 30% duration, 20% density, 50% placeholder
        impact_score = (
            duration_score * 0.3 +
            density_score * 0.2 +
            50.0 * 0.5
        )

        return ImpactMetrics(
            impact_score=impact_score,
            duration_minutes=duration_minutes,
            error_rate_per_min=error_rate,
            service_tier=service_tier,
            blocked_operations=blocked_operations,
            cascade_risk=cascade_risk
        )
```

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_impact_assessor.py -v`
Expected: PASS (4 tests)

**Step 5: Commit**

```bash
git add impact_assessor.py tests/test_impact_assessor.py
git commit -m "feat: add impact assessment - duration and density

- Implement duration scoring (<5min=transient, >60min=chronic)
- Implement density scoring (errors/min rate)
- Add service tier classification (1-4)
- Create ImpactMetrics with partial scoring
- Add comprehensive tests for duration and density

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

### Task 7: Impact Assessment - Blocked Operations & Cascade Risk

**Files:**
- Modify: `tests/test_impact_assessor.py`
- Modify: `impact_assessor.py`

**Step 1: Write failing tests**

```python
# Add to tests/test_impact_assessor.py

from log_parser_v6 import LogEntry


def test_blocked_operations_detection():
    """Should detect blocked operations from error messages."""
    entries = [
        LogEntry(
            timestamp=datetime.now(),
            level="ERROR",
            message="failed to create pod: namespace access denied",
            service="test",
            file_path="logs/test.log",
            category=LogCategory.K8S,
            raw_line=""
        ),
        LogEntry(
            timestamp=datetime.now(),
            level="ERROR",
            message="failed to create CRD: API access forbidden",
            service="test",
            file_path="logs/test.log",
            category=LogCategory.K8S,
            raw_line=""
        ),
    ]

    failure_group = FailureGroup(
        id="TEST005",
        service="test-service",
        error_pattern="test_error",
        time_window_start=datetime.now(),
        time_window_end=datetime.now(),
        occurrences=2,
        category=LogCategory.K8S,
        all_occurrences=entries
    )

    assessor = ImpactAssessor()
    metrics = assessor.assess_impact(failure_group)

    # Should detect resource_creation and namespace_access
    assert 'resource_creation' in metrics.blocked_operations
    assert 'namespace_access' in metrics.blocked_operations


def test_cascade_risk_tier1():
    """Tier 1 services should have high cascade risk."""
    failure_group = FailureGroup(
        id="TEST006",
        service="kube-apiserver",  # Tier 1
        error_pattern="test_error",
        time_window_start=datetime.now(),
        time_window_end=datetime.now() + timedelta(minutes=30),
        occurrences=100,
        category=LogCategory.K8S
    )

    assessor = ImpactAssessor()
    metrics = assessor.assess_impact(failure_group)

    # Tier 1 + high occurrences = high cascade risk
    assert metrics.cascade_risk == "high"


def test_full_impact_score():
    """Complete impact score with all factors."""
    entries = [
        LogEntry(
            timestamp=datetime.now(),
            level="ERROR",
            message="failed to authenticate: connection refused",
            service="kubese-admission",
            file_path="logs/test.log",
            category=LogCategory.K8S,
            raw_line=""
        )
    ] * 100  # 100 errors

    failure_group = FailureGroup(
        id="TEST007",
        service="kubese-admission",  # Tier 1
        error_pattern="auth_failed",
        time_window_start=datetime(2025, 9, 17, 15, 0, 0),
        time_window_end=datetime(2025, 9, 17, 16, 30, 0),  # 90 min
        occurrences=100,
        category=LogCategory.K8S,
        all_occurrences=entries
    )

    assessor = ImpactAssessor()
    metrics = assessor.assess_impact(failure_group)

    # Tier 1 + long duration + auth blocked + high cascade = high impact
    assert metrics.impact_score > 70
    assert metrics.service_tier == 1
    assert 'authentication' in metrics.blocked_operations
    assert metrics.cascade_risk == "high"
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_impact_assessor.py::test_blocked_operations_detection -v`
Expected: FAIL (blocked_operations is empty)

**Step 3: Add implementations**

```python
# Add to impact_assessor.py

    # Operation keywords for detection
    OPERATION_KEYWORDS = {
        'resource_creation': [
            'failed to create', 'cannot create', 'unable to create',
            'creation failed', 'create crd', 'create pod', 'create storage'
        ],
        'namespace_access': [
            'failed to get namespace', 'namespace access', 'namespace denied',
            'cannot access namespace'
        ],
        'authentication': [
            'auth', 'authentication', 'login failed', 'credential',
            'unauthorized', 'forbidden'
        ],
        'authorization': [
            'authorization', 'permission denied', 'access denied',
            'forbidden', 'not authorized'
        ],
        'data_access': [
            'failed to get', 'failed to read', 'cannot read',
            'data access', 'query failed'
        ],
        'network_connectivity': [
            'connection refused', 'no route to host', 'network unreachable',
            'timeout', 'dial tcp', 'connect:'
        ],
        'api_access': [
            'failed to get api', 'api access', 'api group resources',
            'unable to retrieve', 'server apis'
        ]
    }

    def detect_blocked_operations(self, failure_group: FailureGroup) -> List[str]:
        """
        Detect blocked operations from error messages.
        Returns: List of operation types
        """
        operations = set()

        # Sample messages (up to 10 for performance)
        sample_entries = failure_group.all_occurrences[:10]
        messages = [e.message.lower() for e in sample_entries]

        # Check each message against operation keywords
        for msg in messages:
            for operation, keywords in self.OPERATION_KEYWORDS.items():
                if any(keyword in msg for keyword in keywords):
                    operations.add(operation)

        return sorted(list(operations))

    def assess_cascade_risk(self, failure_group: FailureGroup) -> str:
        """
        Assess cascade/ripple effect risk.
        Returns: "low"|"medium"|"high"|"unknown"
        """
        service_tier = self.get_service_tier(failure_group)

        # Tier 1 services have high cascade potential
        if service_tier == 1:
            # High occurrences + Tier 1 = definitely high risk
            if failure_group.occurrences > 50:
                return "high"
            else:
                return "medium"

        # Tier 2 services have medium cascade potential
        elif service_tier == 2:
            if failure_group.occurrences > 100:
                return "high"
            elif failure_group.occurrences > 20:
                return "medium"
            else:
                return "low"

        # Tier 3 & 4 generally low cascade risk
        else:
            if failure_group.occurrences > 500:
                return "medium"
            else:
                return "low"
```

**Step 4: Update assess_impact to use new methods**

```python
# Update assess_impact in impact_assessor.py

    def assess_impact(self, failure_group: FailureGroup) -> ImpactMetrics:
        """
        Calculate overall impact metrics.
        Returns: ImpactMetrics object
        """
        duration_score = self.score_duration(failure_group)
        density_score = self.score_density(failure_group)
        service_tier = self.get_service_tier(failure_group)
        blocked_operations = self.detect_blocked_operations(failure_group)
        cascade_risk = self.assess_cascade_risk(failure_group)

        # Calculate duration in minutes
        duration_minutes = int(
            (failure_group.time_window_end - failure_group.time_window_start).total_seconds() / 60
        )

        # Calculate error rate
        if duration_minutes > 0:
            error_rate = failure_group.occurrences / duration_minutes
        else:
            error_rate = failure_group.occurrences

        # Calculate tier multiplier
        tier_multipliers = {1: 4.0, 2: 2.0, 3: 1.5, 4: 1.0}
        tier_score = 25.0 * tier_multipliers[service_tier]

        # Operation impact score
        operation_score = min(100.0, len(blocked_operations) * 15.0)

        # Cascade risk score
        cascade_scores = {"low": 25.0, "medium": 50.0, "high": 90.0, "unknown": 40.0}
        cascade_score = cascade_scores.get(cascade_risk, 40.0)

        # Weighted impact score
        impact_score = (
            duration_score * 0.3 +
            density_score * 0.2 +
            tier_score * 0.3 +
            operation_score * 0.1 +
            cascade_score * 0.1
        )

        return ImpactMetrics(
            impact_score=min(100.0, impact_score),
            duration_minutes=duration_minutes,
            error_rate_per_min=round(error_rate, 2),
            service_tier=service_tier,
            blocked_operations=blocked_operations,
            cascade_risk=cascade_risk
        )
```

**Step 5: Run tests to verify they pass**

Run: `pytest tests/test_impact_assessor.py -v`
Expected: PASS (7 tests)

**Step 6: Commit**

```bash
git add impact_assessor.py tests/test_impact_assessor.py
git commit -m "feat: complete impact assessment system

- Add blocked operations detection (7 operation types)
- Add cascade risk assessment (tier-based with occurrence scaling)
- Complete weighted impact score (30/20/30/10/10 weights)
- Support authentication, authorization, resource creation detection
- All impact components implemented and tested

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Summary & Next Steps

The implementation plan continues with:
- **Phase 4:** Predictive Pattern Detection (5 pattern types)
- **Phase 5:** Baseline Learning System
- **Phase 6:** Correlation Discovery
- **Phase 7:** CLI Integration & Main Script
- **Phase 8:** Testing & Documentation

This plan provides **bite-sized, testable steps** following TDD principles. Each task takes 15-30 minutes and includes:
- Clear file paths
- Complete code snippets
- Exact test commands with expected output
- Frequent commits with descriptive messages

**Total estimated implementation time: 3-4 weeks** (assuming 2-3 hours/day)

---

Plan complete and saved to `docs/plans/2025-02-07-log-parser-v6-implementation.md`.

**Two execution options:**

**1. Subagent-Driven (this session)** - I dispatch fresh subagent per task, review between tasks, fast iteration

**2. Parallel Session (separate)** - Open new session with executing-plans, batch execution with checkpoints

**Which approach?**
