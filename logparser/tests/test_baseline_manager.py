import pytest
import json
import tempfile
from pathlib import Path
from datetime import datetime
from baseline_manager import BaselineManager
from log_parser_v6 import FailureGroup, LogCategory


@pytest.fixture
def temp_baseline_dir(tmp_path):
    """Create a temporary baseline directory."""
    return tmp_path / ".log_parser"


def test_baseline_storage(temp_baseline_dir):
    """Should store and load baseline data."""
    manager = BaselineManager(str(temp_baseline_dir))

    failure_group = FailureGroup(
        id="TEST001", service="test-service", error_pattern="connection_refused",
        time_window_start=datetime.now(), time_window_end=datetime.now(),
        occurrences=100, category=LogCategory.APP
    )

    # Update baseline
    manager.update_baseline(failure_group)

    # Load and verify
    baseline_data = manager.load_baseline()
    assert "test-service::connection_refused" in baseline_data
    assert baseline_data["test-service::connection_refused"]["occurrences_history"] == [100]


def test_baseline_accumulation(temp_baseline_dir):
    """Should accumulate multiple runs."""
    manager = BaselineManager(str(temp_baseline_dir))

    failure_group = FailureGroup(
        id="TEST001", service="test-service", error_pattern="test_error",
        time_window_start=datetime.now(), time_window_end=datetime.now(),
        occurrences=50, category=LogCategory.APP
    )

    # First run
    manager.update_baseline(failure_group)

    # Second run with different count
    failure_group.occurrences = 75
    manager.update_baseline(failure_group)

    # Third run
    failure_group.occurrences = 60
    manager.update_baseline(failure_group)

    # Verify accumulation
    baseline_data = manager.load_baseline()
    history = baseline_data["test-service::test_error"]["occurrences_history"]
    assert len(history) == 3
    assert history == [50, 75, 60]


def test_anomaly_classification_normal(temp_baseline_dir):
    """Should classify normal occurrences."""
    manager = BaselineManager(str(temp_baseline_dir))

    # Build baseline with consistent values
    failure_group = FailureGroup(
        id="TEST001", service="test-service", error_pattern="test_error",
        time_window_start=datetime.now(), time_window_end=datetime.now(),
        occurrences=100, category=LogCategory.APP
    )

    for count in [90, 95, 100, 105, 110]:
        failure_group.occurrences = count
        manager.update_baseline(failure_group)

    # Test with value in normal range
    failure_group.occurrences = 102
    status = manager.classify_anomaly(failure_group)

    assert status.classification == "normal"
    assert status.severity == "low"


def test_anomaly_classification_anomalous(temp_baseline_dir):
    """Should classify anomalous occurrences."""
    manager = BaselineManager(str(temp_baseline_dir))

    # Build baseline
    failure_group = FailureGroup(
        id="TEST001", service="test-service", error_pattern="test_error",
        time_window_start=datetime.now(), time_window_end=datetime.now(),
        occurrences=100, category=LogCategory.APP
    )

    for count in [90, 95, 100, 105, 110]:
        failure_group.occurrences = count
        manager.update_baseline(failure_group)

    # Test with anomalous value (way above max of 110)
    failure_group.occurrences = 500
    status = manager.classify_anomaly(failure_group)

    assert status.classification == "anomalous"
    assert status.severity in ["high", "critical"]


def test_insufficient_data(temp_baseline_dir):
    """Should handle insufficient baseline data."""
    manager = BaselineManager(str(temp_baseline_dir))

    failure_group = FailureGroup(
        id="TEST001", service="test-service", error_pattern="new_error",
        time_window_start=datetime.now(), time_window_end=datetime.now(),
        occurrences=100, category=LogCategory.APP
    )

    # No baseline data yet
    status = manager.classify_anomaly(failure_group)

    assert status.classification == "insufficient_data"
    assert status.severity == "unknown"
