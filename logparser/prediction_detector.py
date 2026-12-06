"""Predictive pattern detection module for log analysis."""

from typing import List
from datetime import timedelta
from log_parser_v6 import FailureGroup, PredictionFlag, TIER_1_SERVICES


class PredictionDetector:
    """Detect predictive patterns in failure groups."""

    def detect_patterns(self, failure_group: FailureGroup) -> List[PredictionFlag]:
        """
        Detect all predictive patterns for a failure group.
        Returns: List of PredictionFlag objects
        """
        flags = []

        # Detect various patterns
        flags.extend(self._detect_acceleration(failure_group))
        flags.extend(self._detect_bursting(failure_group))
        flags.extend(self._detect_critical_threshold(failure_group))

        return flags

    def _detect_acceleration(self, failure_group: FailureGroup) -> List[PredictionFlag]:
        """Detect error rate acceleration."""
        flags = []

        entries = [e for e in failure_group.all_occurrences if e.timestamp]
        if len(entries) < 10:
            return flags

        # Sort by timestamp
        sorted_entries = sorted(entries, key=lambda e: e.timestamp)

        # Split into thirds and compare rates
        third = len(sorted_entries) // 3
        if third < 3:
            return flags

        first_third = sorted_entries[:third]
        last_third = sorted_entries[-third:]

        # Calculate rates
        first_duration = (first_third[-1].timestamp - first_third[0].timestamp).total_seconds() / 60
        last_duration = (last_third[-1].timestamp - last_third[0].timestamp).total_seconds() / 60

        if first_duration == 0 or last_duration == 0:
            return flags

        first_rate = len(first_third) / first_duration
        last_rate = len(last_third) / last_duration

        # Check for acceleration (2x or more increase)
        if last_rate >= first_rate * 2:
            severity = "critical" if last_rate >= first_rate * 4 else "warning"
            flags.append(PredictionFlag(
                type="error_rate_acceleration",
                severity=severity,
                confidence=min(95.0, 70.0 + (last_rate / first_rate) * 5),
                message=f"Error rate accelerating: {first_rate:.1f}/min → {last_rate:.1f}/min ({last_rate/first_rate:.1f}x increase)"
            ))

        return flags

    def _detect_bursting(self, failure_group: FailureGroup) -> List[PredictionFlag]:
        """Detect bursting pattern (errors in concentrated bursts)."""
        flags = []

        entries = [e for e in failure_group.all_occurrences if e.timestamp]
        if len(entries) < 10:
            return flags

        sorted_entries = sorted(entries, key=lambda e: e.timestamp)

        # Look for bursts: groups of errors within short time windows
        burst_window = 60  # 60 seconds
        bursts = []
        i = 0

        while i < len(sorted_entries):
            burst_start = sorted_entries[i].timestamp
            burst_count = 1
            j = i + 1

            while j < len(sorted_entries):
                if (sorted_entries[j].timestamp - burst_start).total_seconds() <= burst_window:
                    burst_count += 1
                    j += 1
                else:
                    break

            if burst_count >= 10:  # At least 10 errors in burst
                bursts.append(burst_count)

            i = j if j > i else i + 1

        # If we found multiple bursts, flag it
        if len(bursts) >= 2:
            avg_burst_size = sum(bursts) / len(bursts)
            flags.append(PredictionFlag(
                type="bursting_pattern",
                severity="warning",
                confidence=min(90.0, 60.0 + len(bursts) * 5),
                message=f"Bursting pattern detected: {len(bursts)} bursts (avg {avg_burst_size:.0f} errors/burst)"
            ))

        return flags

    def _detect_critical_threshold(self, failure_group: FailureGroup) -> List[PredictionFlag]:
        """Detect when error rates exceed critical thresholds."""
        flags = []

        duration_minutes = (
            failure_group.time_window_end - failure_group.time_window_start
        ).total_seconds() / 60

        if duration_minutes == 0:
            return flags

        error_rate = failure_group.occurrences / duration_minutes

        # Tier-based thresholds
        if failure_group.service.lower() in TIER_1_SERVICES:
            # Tier 1: Critical services
            critical_threshold = 50  # 50 errors/min
            warning_threshold = 20
        else:
            # Other services
            critical_threshold = 100
            warning_threshold = 50

        if error_rate >= critical_threshold:
            flags.append(PredictionFlag(
                type="critical_threshold_exceeded",
                severity="critical",
                confidence=95.0,
                message=f"Critical error rate: {error_rate:.1f}/min (threshold: {critical_threshold}/min)"
            ))
        elif error_rate >= warning_threshold:
            flags.append(PredictionFlag(
                type="threshold_warning",
                severity="warning",
                confidence=85.0,
                message=f"High error rate: {error_rate:.1f}/min (warning threshold: {warning_threshold}/min)"
            ))

        return flags
