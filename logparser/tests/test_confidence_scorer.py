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
