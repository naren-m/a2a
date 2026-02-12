import pytest
from datetime import datetime, timedelta
from prediction_detector import PredictionDetector
from log_parser_v6 import FailureGroup, LogCategory, LogEntry


def test_acceleration_detection():
    """Should detect error rate acceleration."""
    # Create entries with accelerating pattern
    entries = []
    start_time = datetime(2025, 9, 17, 15, 0, 0)

    # First 10 min: 1 error/min, Next 10 min: 2 errors/min, Last 10 min: 4 errors/min
    for i in range(10):
        entries.append(LogEntry(
            timestamp=start_time + timedelta(minutes=i),
            level="ERROR", message="test", service="test",
            file_path="test.log", category=LogCategory.APP, raw_line=""
        ))
    for i in range(20):
        entries.append(LogEntry(
            timestamp=start_time + timedelta(minutes=10 + i//2),
            level="ERROR", message="test", service="test",
            file_path="test.log", category=LogCategory.APP, raw_line=""
        ))
    for i in range(40):
        entries.append(LogEntry(
            timestamp=start_time + timedelta(minutes=20 + i//4),
            level="ERROR", message="test", service="test",
            file_path="test.log", category=LogCategory.APP, raw_line=""
        ))

    failure_group = FailureGroup(
        id="TEST001", service="test-service", error_pattern="test_error",
        time_window_start=start_time,
        time_window_end=start_time + timedelta(minutes=30),
        occurrences=len(entries), category=LogCategory.APP,
        all_occurrences=entries
    )

    detector = PredictionDetector()
    flags = detector.detect_patterns(failure_group)

    # Should detect acceleration
    acceleration_flags = [f for f in flags if f.type == "error_rate_acceleration"]
    assert len(acceleration_flags) > 0
    assert acceleration_flags[0].severity in ["warning", "critical"]


def test_bursting_detection():
    """Should detect bursting pattern."""
    entries = []
    start_time = datetime(2025, 9, 17, 15, 0, 0)

    # Create burst: 50 errors in 1 minute, then quiet for 9 min, repeat
    for burst in range(3):
        base_time = start_time + timedelta(minutes=burst * 10)
        for i in range(50):
            entries.append(LogEntry(
                timestamp=base_time + timedelta(seconds=i),
                level="ERROR", message="test", service="test",
                file_path="test.log", category=LogCategory.APP, raw_line=""
            ))

    failure_group = FailureGroup(
        id="TEST002", service="test-service", error_pattern="test_error",
        time_window_start=start_time,
        time_window_end=start_time + timedelta(minutes=30),
        occurrences=len(entries), category=LogCategory.APP,
        all_occurrences=entries
    )

    detector = PredictionDetector()
    flags = detector.detect_patterns(failure_group)

    # Should detect bursting
    burst_flags = [f for f in flags if f.type == "bursting_pattern"]
    assert len(burst_flags) > 0


def test_critical_threshold_detection():
    """Should detect when errors exceed critical thresholds."""
    entries = []
    start_time = datetime(2025, 9, 17, 15, 0, 0)

    # Create 1000 errors in 10 minutes (100/min - way above threshold)
    for i in range(1000):
        entries.append(LogEntry(
            timestamp=start_time + timedelta(seconds=i * 0.6),
            level="ERROR", message="test", service="kubese-admission",
            file_path="test.log", category=LogCategory.K8S, raw_line=""
        ))

    failure_group = FailureGroup(
        id="TEST003", service="kubese-admission", error_pattern="test_error",
        time_window_start=start_time,
        time_window_end=start_time + timedelta(minutes=10),
        occurrences=len(entries), category=LogCategory.K8S,
        all_occurrences=entries
    )

    detector = PredictionDetector()
    flags = detector.detect_patterns(failure_group)

    # Should detect critical threshold exceeded
    threshold_flags = [f for f in flags if f.type == "critical_threshold_exceeded"]
    assert len(threshold_flags) > 0
    assert threshold_flags[0].severity == "critical"
