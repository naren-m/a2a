import pytest
from datetime import datetime, timedelta
from impact_assessor import ImpactAssessor
from log_parser_v6 import FailureGroup, LogCategory, LogEntry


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
