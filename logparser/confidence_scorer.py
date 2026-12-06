"""Confidence scoring module for log analysis."""

import statistics
from typing import List
from datetime import timedelta
from log_parser_v6 import (
    FailureGroup, ConfidenceBreakdown, LogCategory,
    TIER_1_SERVICES, TIER_2_SERVICES, TIER_3_SERVICES,
)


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
        if service in TIER_1_SERVICES:
            return 95.0
        elif service in TIER_2_SERVICES:
            return 75.0
        elif service in TIER_3_SERVICES:
            return 55.0
        else:
            # Tier 4 (unknown) - check category as fallback
            if failure_group.category == LogCategory.K8S:
                return 60.0  # Unknown K8s service = medium-high
            elif failure_group.category == LogCategory.INFRA:
                return 45.0  # Unknown infra = medium
            else:
                return 30.0  # Unknown app = low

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
