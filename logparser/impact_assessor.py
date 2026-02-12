"""Impact assessment module for log analysis."""

from typing import List, Tuple
from log_parser_v6 import (
    FailureGroup, ImpactMetrics, LogCategory,
    TIER_1_SERVICES, TIER_2_SERVICES, TIER_3_SERVICES,
)


class ImpactAssessor:
    """Assess business/system impact of failure groups."""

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
            return 30.0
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

        if service in TIER_1_SERVICES:
            return 1
        elif service in TIER_2_SERVICES:
            return 2
        elif service in TIER_3_SERVICES:
            return 3
        else:
            return 4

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
