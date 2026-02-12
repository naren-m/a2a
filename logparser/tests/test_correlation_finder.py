import pytest
from datetime import datetime, timedelta
from correlation_finder import CorrelationFinder
from log_parser_v6 import FailureGroup, LogCategory


def test_simultaneous_correlation():
    """Should detect simultaneous failures."""
    start = datetime(2025, 9, 17, 15, 0, 0)

    fg1 = FailureGroup(
        id="FG001", service="service-a", error_pattern="error_a",
        time_window_start=start,
        time_window_end=start + timedelta(minutes=10),
        occurrences=100, category=LogCategory.APP
    )

    fg2 = FailureGroup(
        id="FG002", service="service-b", error_pattern="error_b",
        time_window_start=start,
        time_window_end=start + timedelta(minutes=10),
        occurrences=100, category=LogCategory.APP
    )

    finder = CorrelationFinder()
    correlations = finder.find_correlations([fg1, fg2])

    assert "FG001" in correlations
    assert len(correlations["FG001"]) > 0
    assert "simultaneous" in correlations["FG001"][0].message


def test_sequential_correlation():
    """Should detect sequential failures (one precedes another)."""
    start = datetime(2025, 9, 17, 15, 0, 0)

    fg1 = FailureGroup(
        id="FG001", service="service-a", error_pattern="error_a",
        time_window_start=start,
        time_window_end=start + timedelta(minutes=10),
        occurrences=100, category=LogCategory.APP
    )

    fg2 = FailureGroup(
        id="FG002", service="service-b", error_pattern="error_b",
        time_window_start=start + timedelta(minutes=5),  # Starts 5 min later
        time_window_end=start + timedelta(minutes=15),
        occurrences=100, category=LogCategory.APP
    )

    finder = CorrelationFinder()
    correlations = finder.find_correlations([fg1, fg2])

    assert "FG001" in correlations
    assert len(correlations["FG001"]) > 0
    assert "precedes" in correlations["FG001"][0].message


def test_no_correlation():
    """Should not detect correlation for non-overlapping failures."""
    start = datetime(2025, 9, 17, 15, 0, 0)

    fg1 = FailureGroup(
        id="FG001", service="service-a", error_pattern="error_a",
        time_window_start=start,
        time_window_end=start + timedelta(minutes=5),
        occurrences=100, category=LogCategory.APP
    )

    fg2 = FailureGroup(
        id="FG002", service="service-b", error_pattern="error_b",
        time_window_start=start + timedelta(minutes=20),  # Much later
        time_window_end=start + timedelta(minutes=25),
        occurrences=100, category=LogCategory.APP
    )

    finder = CorrelationFinder()
    correlations = finder.find_correlations([fg1, fg2])

    # Should not find significant correlation
    assert len(correlations) == 0
