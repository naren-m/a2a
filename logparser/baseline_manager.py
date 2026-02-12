"""Baseline learning and anomaly detection module."""

import json
import statistics
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
from log_parser_v6 import FailureGroup, AnomalyStatus

_MIN_HISTORY_FOR_STATS = 3
_MIN_HISTORY_FOR_QUANTILES = 4


def _compute_stats(history: List[int]) -> Dict:
    """Compute percentile statistics from occurrence history.

    Requires at least _MIN_HISTORY_FOR_STATS data points.
    Falls back to min/max when fewer than _MIN_HISTORY_FOR_QUANTILES points
    are available for proper quartile calculation.
    """
    has_quantiles = len(history) >= _MIN_HISTORY_FOR_QUANTILES
    quantiles = statistics.quantiles(history, n=4) if has_quantiles else None
    return {
        "median": statistics.median(history),
        "p25": quantiles[0] if quantiles else min(history),
        "p75": quantiles[2] if quantiles else max(history),
        "max": max(history),
        "count": len(history),
    }


class BaselineManager:
    """Manage baseline learning and anomaly detection."""

    def __init__(self, baseline_dir: Optional[str] = None):
        """Initialize baseline manager.

        Args:
            baseline_dir: Directory to store baseline data. Defaults to ~/.log_parser
        """
        self.baseline_dir = Path(baseline_dir) if baseline_dir else Path.home() / ".log_parser"
        self.baseline_dir.mkdir(parents=True, exist_ok=True)
        self.baseline_file = self.baseline_dir / "baseline.json"

    def load_baseline(self) -> Dict:
        """Load baseline data from file."""
        if not self.baseline_file.exists():
            return {}

        try:
            with open(self.baseline_file, 'r') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            return {}

    def save_baseline(self, data: Dict) -> None:
        """Save baseline data to file. Writes atomically via temp file."""
        tmp_file = self.baseline_file.with_suffix(".tmp")
        try:
            with open(tmp_file, 'w') as f:
                json.dump(data, f, indent=2)
            tmp_file.replace(self.baseline_file)
        except IOError:
            tmp_file.unlink(missing_ok=True)
            raise

    def _get_pattern_key(self, failure_group: FailureGroup) -> str:
        """Generate unique key for failure pattern."""
        return f"{failure_group.service}::{failure_group.error_pattern}"

    def update_baseline(self, failure_group: FailureGroup) -> None:
        """Update baseline with new occurrence data.

        Args:
            failure_group: FailureGroup to add to baseline
        """
        baseline_data = self.load_baseline()
        pattern_key = self._get_pattern_key(failure_group)
        now = datetime.now().isoformat()

        if pattern_key not in baseline_data:
            baseline_data[pattern_key] = {
                "service": failure_group.service,
                "error_pattern": failure_group.error_pattern,
                "category": failure_group.category.value,
                "occurrences_history": [],
                "first_seen": now,
                "last_updated": now,
            }

        entry = baseline_data[pattern_key]
        entry["occurrences_history"].append(failure_group.occurrences)
        entry["last_updated"] = now

        history = entry["occurrences_history"]
        if len(history) >= _MIN_HISTORY_FOR_STATS:
            entry["stats"] = _compute_stats(history)

        self.save_baseline(baseline_data)

    def classify_anomaly(self, failure_group: FailureGroup) -> AnomalyStatus:
        """Classify occurrence as normal or anomalous based on baseline.

        Args:
            failure_group: FailureGroup to classify

        Returns:
            AnomalyStatus with classification and severity
        """
        baseline_data = self.load_baseline()
        pattern_key = self._get_pattern_key(failure_group)

        pattern = baseline_data.get(pattern_key, {})
        stats = pattern.get("stats")
        if not stats:
            return AnomalyStatus(
                classification="insufficient_data",
                severity="unknown",
                message=f"No baseline data available (need at least {_MIN_HISTORY_FOR_STATS} historical runs)",
            )

        current = failure_group.occurrences
        p75 = stats["p75"]
        max_seen = stats["max"]

        classification, severity, message = _classify_occurrence(current, p75, max_seen)

        baseline_comparison = {
            "current": current,
            "median": stats["median"],
            "p25": stats["p25"],
            "p75": p75,
            "max": max_seen,
            "historical_runs": stats["count"],
        }

        return AnomalyStatus(
            classification=classification,
            baseline_comparison=baseline_comparison,
            severity=severity,
            message=message,
        )


def _classify_occurrence(current: int, p75: float, max_seen: float) -> tuple:
    """Classify an occurrence count against baseline thresholds.

    Returns (classification, severity, message) tuple.
    """
    double_p75 = 2 * p75

    if current <= p75:
        return "normal", "low", f"Within normal range (<=P75: {p75})"

    if current <= double_p75:
        return "elevated", "medium", f"Elevated (P75 to 2xP75: {p75} to {double_p75})"

    if current <= max_seen:
        return "high", "high", f"High occurrence (2xP75 to max: {double_p75} to {max_seen})"

    if max_seen > 0:
        percent_above = ((current - max_seen) / max_seen) * 100
        return "anomalous", "critical", (
            f"Anomalous: {current} (exceeds historical max of {max_seen} by {percent_above:.0f}%)"
        )

    return "anomalous", "critical", (
        f"Anomalous: {current} (exceeds historical max of {max_seen})"
    )
