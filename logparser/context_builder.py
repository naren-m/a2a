#!/usr/bin/env python3
"""
Rich context builder for LLM analysis.

Combines heuristic metrics with raw log samples to create comprehensive
prompts that give LLMs full context for root cause analysis.
"""

from typing import Dict, List, Optional, Any


class RichContextBuilder:
    """
    Builds rich context strings combining heuristic analysis with raw logs.

    The context is designed to provide LLMs with:
    1. Quantitative metrics from heuristic analysis
    2. Raw log evidence showing actual error messages
    3. Temporal patterns and anomaly information
    4. Correlation and impact data
    """

    def __init__(self, max_log_samples: int = 5):
        """
        Initialize context builder.

        Args:
            max_log_samples: Maximum number of raw log samples to include
        """
        self.max_log_samples = max_log_samples

    def build_context_for_failure_group(
        self,
        failure_group: Dict[str, Any],
        raw_log_samples: List[Dict[str, Any]],
        baseline_data: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Build rich context for a single failure group.

        Args:
            failure_group: Heuristic analysis results for this failure group
            raw_log_samples: Sample log entries showing actual errors
            baseline_data: Optional historical baseline for anomaly context

        Returns:
            Formatted context string ready for LLM consumption
        """
        sections = []

        # Section 1: Failure Group Overview
        sections.append(self._build_overview_section(failure_group))

        # Section 2: Heuristic Metrics
        sections.append(self._build_metrics_section(failure_group))

        # Section 3: Impact Analysis
        if "impact_metrics" in failure_group:
            sections.append(self._build_impact_section(failure_group["impact_metrics"]))

        # Section 4: Anomaly Status
        if "anomaly_status" in failure_group:
            sections.append(self._build_anomaly_section(
                failure_group["anomaly_status"],
                baseline_data
            ))

        # Section 5: Correlations
        if "correlations" in failure_group and failure_group["correlations"]:
            sections.append(self._build_correlation_section(failure_group["correlations"]))

        # Section 6: Raw Log Evidence
        sections.append(self._build_log_evidence_section(raw_log_samples))

        return "\n\n".join(sections)

    def build_analysis_prompt(
        self,
        failure_group: Dict[str, Any],
        raw_log_samples: List[Dict[str, Any]],
        baseline_data: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Build complete analysis prompt with instructions + context.

        Args:
            failure_group: Heuristic analysis results
            raw_log_samples: Sample log entries
            baseline_data: Optional historical baseline

        Returns:
            Complete prompt ready for LLM generation
        """
        # Build the context
        context = self.build_context_for_failure_group(
            failure_group,
            raw_log_samples,
            baseline_data
        )

        # Add analysis instructions
        instructions = """You are an expert systems reliability engineer analyzing log failures.

**Your Task:**
Analyze the failure pattern below and provide:
1. **Executive Summary**: High-level summary (100-400 chars) for stakeholders
2. **Root Cause Hypotheses**: 1-3 ranked hypotheses with likelihood scores (0-100)
3. **Technical Reasoning**: Detailed explanation supporting each hypothesis (50-500 chars)
4. **Supporting Evidence**: Key evidence points from heuristics and logs
5. **Remediation Steps**: 1-5 actionable steps to resolve the issue
6. **Confidence Assessment**: Your confidence in this analysis (0-100)

**Context:**
"""

        return instructions + "\n\n" + context

    def _build_overview_section(self, fg: Dict[str, Any]) -> str:
        """Build failure group overview section."""
        lines = [
            "## Failure Group Overview",
            f"**Failure Group ID:** {fg.get('id', 'Unknown')}",
            f"**Service:** {fg.get('service', 'Unknown')}",
            f"**Error Pattern:** {fg.get('error_pattern', 'Unknown')}"
        ]

        if "occurrences" in fg:
            lines.append(f"**Occurrences:** {fg['occurrences']}")

        if "time_window" in fg:
            tw = fg["time_window"]
            lines.append(f"**Time Window:** {tw.get('start', 'Unknown')} to {tw.get('end', 'Unknown')}")
            if "duration_minutes" in tw:
                lines.append(f"**Duration:** {tw['duration_minutes']:.1f} minutes")

        return "\n".join(lines)

    def _build_metrics_section(self, fg: Dict[str, Any]) -> str:
        """Build heuristic metrics section."""
        lines = ["## Heuristic Metrics"]

        # Confidence Score
        if "confidence_score" in fg:
            lines.append(f"**Confidence Score:** {fg['confidence_score']:.1f}/100")

            if "confidence_breakdown" in fg:
                cb = fg["confidence_breakdown"]
                lines.append("**Confidence Breakdown:**")
                for key, value in cb.items():
                    label = key.replace('_', ' ').title()
                    lines.append(f"  - {label}: {value:.1f}/100")

        return "\n".join(lines)

    def _build_impact_section(self, impact: Dict[str, Any]) -> str:
        """Build impact analysis section."""
        lines = ["## Impact Analysis"]

        if "impact_score" in impact:
            lines.append(f"**Impact Score:** {impact['impact_score']:.1f}/100")

        if "error_rate_per_min" in impact:
            lines.append(f"**Error Rate:** {impact['error_rate_per_min']:.2f} errors/min")

        if "service_tier" in impact:
            lines.append(f"**Service Tier:** {impact['service_tier']} (1=critical, 4=low)")

        if "blocked_operations" in impact and impact["blocked_operations"]:
            lines.append("**Blocked Operations:**")
            for op in impact["blocked_operations"]:
                lines.append(f"  - {op}")

        if "cascade_risk" in impact:
            lines.append(f"**Cascade Risk:** {impact['cascade_risk'].title()}")

        return "\n".join(lines)

    def _build_anomaly_section(
        self,
        anomaly: Dict[str, Any],
        baseline: Optional[Dict[str, Any]]
    ) -> str:
        """Build anomaly status section."""
        lines = ["## Anomaly Analysis"]

        if "classification" in anomaly:
            lines.append(f"**Anomaly Status:** {anomaly['classification'].title()}")

        if "severity" in anomaly:
            lines.append(f"**Severity:** {anomaly['severity'].title()}")

        if "baseline_comparison" in anomaly:
            bc = anomaly["baseline_comparison"]
            lines.append("**Current vs Historical Baseline:**")
            lines.append(f"  - Current: {bc.get('current', 'N/A')}")
            lines.append(f"  - Median: {bc.get('median', 'N/A')}")
            lines.append(f"  - P75: {bc.get('p75', 'N/A')}")
            lines.append(f"  - Max: {bc.get('max', 'N/A')}")

        if baseline:
            lines.append("**Baseline Data:**")
            for key, value in baseline.items():
                label = key.replace('_', ' ').title()
                lines.append(f"  - {label}: {value}")

        return "\n".join(lines)

    def _build_correlation_section(self, correlations: List[Dict[str, Any]]) -> str:
        """Build correlation analysis section."""
        lines = ["## Correlation Analysis"]

        for i, corr in enumerate(correlations, 1):
            lines.append(f"**Correlation {i}:**")
            if "related_pattern" in corr:
                lines.append(f"  - Related Pattern: {corr['related_pattern']}")
            if "correlation_strength" in corr:
                lines.append(f"  - Strength: {corr['correlation_strength']:.2f}")
            if "temporal_offset_minutes" in corr:
                lines.append(f"  - Temporal Offset: {corr['temporal_offset_minutes']} minutes")

        return "\n".join(lines)

    def _build_log_evidence_section(self, logs: List[Dict[str, Any]]) -> str:
        """Build raw log evidence section."""
        lines = ["## Raw Log Evidence"]

        if not logs:
            lines.append("*No log samples available*")
            return "\n".join(lines)

        # Limit number of samples
        samples = logs[:self.max_log_samples]

        lines.append(f"**Sample Log Entries** (showing {len(samples)} of {len(logs)}):\n")

        for i, log in enumerate(samples, 1):
            timestamp = log.get('timestamp', 'Unknown time')
            level = log.get('level', 'UNKNOWN')
            message = log.get('message', 'No message')

            lines.append(f"{i}. [{timestamp}] [{level}] {message}")

        if len(logs) > self.max_log_samples:
            lines.append(f"\n*({len(logs) - self.max_log_samples} additional log entries omitted)*")

        return "\n".join(lines)
