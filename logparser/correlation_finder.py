"""Correlation discovery module for log analysis."""

from typing import List, Dict, Optional, Tuple
from log_parser_v6 import FailureGroup, CorrelationWarning

MINIMUM_CORRELATION_STRENGTH = 0.3
SIMULTANEOUS_OVERLAP_THRESHOLD = 0.8
SEQUENTIAL_STRENGTH_FACTOR = 0.8


class CorrelationFinder:
    """Discover temporal correlations between failure groups."""

    def find_correlations(
        self, failure_groups: List[FailureGroup]
    ) -> Dict[str, List[CorrelationWarning]]:
        """Find temporal correlations between failure groups.

        Compares all unique pairs of failure groups for time-window overlap
        and returns correlation warnings keyed by the earlier group's ID.

        Args:
            failure_groups: List of FailureGroup objects to analyze.

        Returns:
            Dictionary mapping failure group IDs to their correlation warnings.
        """
        correlations: Dict[str, List[CorrelationWarning]] = {}

        for i, fg1 in enumerate(failure_groups):
            warnings = []

            for fg2 in failure_groups[i + 1:]:
                warning = self._build_correlation_warning(fg1, fg2)
                if warning is not None:
                    warnings.append(warning)

            if warnings:
                correlations[fg1.id] = warnings

        return correlations

    def _build_correlation_warning(
        self, fg1: FailureGroup, fg2: FailureGroup
    ) -> Optional[CorrelationWarning]:
        """Build a correlation warning for a pair of failure groups, if correlated."""
        result = self._check_temporal_overlap(fg1, fg2)
        if result is None:
            return None

        strength, relationship = result
        return CorrelationWarning(
            correlation_id=f"{fg1.id}↔{fg2.id}",
            message=f"Correlated with {fg2.service}/{fg2.error_pattern} ({relationship})",
            correlation_strength=strength,
            action=_suggest_action(fg1, fg2, relationship),
        )

    def _check_temporal_overlap(
        self, fg1: FailureGroup, fg2: FailureGroup
    ) -> Optional[Tuple[float, str]]:
        """Check if two failure groups overlap in time.

        Returns:
            Tuple of (strength, relationship_type) or None if no significant overlap.
        """
        overlap_start = max(fg1.time_window_start, fg2.time_window_start)
        overlap_end = min(fg1.time_window_end, fg2.time_window_end)

        if overlap_start >= overlap_end:
            return None

        overlap_seconds = (overlap_end - overlap_start).total_seconds()
        fg1_overlap_pct = _overlap_percentage(overlap_seconds, fg1)
        fg2_overlap_pct = _overlap_percentage(overlap_seconds, fg2)

        strength, relationship = _classify_relationship(
            fg1, fg2, fg1_overlap_pct, fg2_overlap_pct
        )

        if strength < MINIMUM_CORRELATION_STRENGTH:
            return None

        return (strength, relationship)


def _overlap_percentage(overlap_seconds: float, fg: FailureGroup) -> float:
    """Calculate what fraction of a failure group's duration is overlapped."""
    duration = (fg.time_window_end - fg.time_window_start).total_seconds()
    if duration <= 0:
        return 0.0
    return overlap_seconds / duration


def _classify_relationship(
    fg1: FailureGroup,
    fg2: FailureGroup,
    fg1_overlap_pct: float,
    fg2_overlap_pct: float,
) -> Tuple[float, str]:
    """Classify the temporal relationship and compute correlation strength."""
    both_highly_overlapping = (
        fg1_overlap_pct > SIMULTANEOUS_OVERLAP_THRESHOLD
        and fg2_overlap_pct > SIMULTANEOUS_OVERLAP_THRESHOLD
    )

    if both_highly_overlapping:
        return min(fg1_overlap_pct, fg2_overlap_pct), "simultaneous"

    if fg1.time_window_start < fg2.time_window_start:
        return fg2_overlap_pct * SEQUENTIAL_STRENGTH_FACTOR, "precedes"

    return fg1_overlap_pct * SEQUENTIAL_STRENGTH_FACTOR, "follows"


def _suggest_action(fg1: FailureGroup, fg2: FailureGroup, relationship: str) -> str:
    """Suggest an investigation action based on the correlation relationship."""
    actions = {
        "simultaneous": "Investigate common root cause",
        "precedes": f"Check if {fg1.service} failure caused {fg2.service} issues",
        "follows": f"Check if {fg2.service} failure caused {fg1.service} issues",
    }
    return actions.get(relationship, "Investigate relationship")
