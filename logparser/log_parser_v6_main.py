#!/usr/bin/env python3
"""
Log Parser v6 - Intelligent Log Analysis with Machine Learning

Enhancements over v5:
1. Confidence scoring (4 weighted factors)
2. Impact assessment (duration, density, operations, cascade)
3. Predictive pattern detection (acceleration, bursting, thresholds)
4. Baseline learning and anomaly detection
5. Correlation discovery between failure groups

Usage:
    python log_parser_v6_main.py <log_directory> [options]

This script integrates with log_parser_v5.py for proven parsing logic.
For standalone usage, ensure log_parser_v5.py is in the same directory.
"""

import sys
import json
import argparse
from pathlib import Path
from typing import List

# Import v6 data structures and enhancement modules
from log_parser_v6 import FailureGroup, Predictions
from confidence_scorer import ConfidenceScorer
from impact_assessor import ImpactAssessor
from prediction_detector import PredictionDetector
from baseline_manager import BaselineManager
from correlation_finder import CorrelationFinder


class LogParserV6:
    """Enhanced log parser with v6 intelligence."""

    def __init__(self, baseline_dir: str = None):
        """Initialize v6 parser with all enhancement modules."""
        # V6 enhancement modules
        self.confidence_scorer = ConfidenceScorer()
        self.impact_assessor = ImpactAssessor()
        self.prediction_detector = PredictionDetector()
        self.baseline_manager = BaselineManager(baseline_dir)
        self.correlation_finder = CorrelationFinder()

    def enhance_failure_group(self, fg: FailureGroup) -> FailureGroup:
        """
        Enhance a failure group with v6 intelligence.

        Args:
            fg: Failure group from v5 parser

        Returns:
            Enhanced failure group with all v6 fields populated
        """
        # Confidence scoring
        confidence_score, confidence_breakdown = self.confidence_scorer.score_confidence(fg)
        fg.confidence_score = confidence_score
        fg.confidence_breakdown = confidence_breakdown

        # Impact assessment
        fg.impact_metrics = self.impact_assessor.assess_impact(fg)

        # Anomaly detection (if baseline exists)
        fg.anomaly_status = self.baseline_manager.classify_anomaly(fg)

        # Predictive patterns
        prediction_flags = self.prediction_detector.detect_patterns(fg)
        if prediction_flags or fg.anomaly_status.classification != "insufficient_data":
            fg.predictions = Predictions(flags=prediction_flags)

        return fg

    def add_correlations(self, failure_groups: List[FailureGroup]) -> None:
        """
        Add correlation warnings to failure groups.

        Args:
            failure_groups: List of enhanced failure groups
        """
        correlations = self.correlation_finder.find_correlations(failure_groups)

        for fg in failure_groups:
            if fg.id in correlations and hasattr(fg, 'predictions') and fg.predictions:
                fg.predictions.correlation_warnings = correlations[fg.id]
            elif fg.id in correlations:
                fg.predictions = Predictions(correlation_warnings=correlations[fg.id])

    def update_baselines(self, failure_groups: List[FailureGroup]) -> None:
        """
        Update baseline knowledge base with current run.

        Args:
            failure_groups: List of failure groups to add to baseline
        """
        for fg in failure_groups:
            self.baseline_manager.update_baseline(fg)

    def analyze_logs(self, log_dir: Path, update_baseline: bool = True) -> dict:
        """
        Analyze logs with full v6 intelligence.

        This method requires log_parser_v5.py to be available for parsing.
        It will import and use v5's proven parsing logic, then enhance with v6 intelligence.

        Args:
            log_dir: Directory containing log files
            update_baseline: Whether to update baseline with this run

        Returns:
            Analysis results dictionary
        """
        # Import v5 analyzer (done here to provide better error messages)
        try:
            from log_parser_v5 import LogAnalyzer
        except ImportError:
            print("\n❌ Error: log_parser_v5.py not found in the same directory.")
            print("   log_parser_v6 requires log_parser_v5.py for proven parsing logic.")
            print("   Please ensure log_parser_v5.py is in the same directory.\n")
            sys.exit(1)

        # Use v5 proven parsing and grouping logic
        print(f"📂 Analyzing logs from {log_dir}...")

        try:
            v5_analyzer = LogAnalyzer(str(log_dir.parent))
            v5_analyzer.parse_all_logs()
            v5_analyzer.filter_errors()
            v5_analyzer.group_failures()

            failure_groups = v5_analyzer.failure_groups

            print(f"📊 Found {len(v5_analyzer.error_entries)} error entries")
            print(f"🔍 Identified {len(failure_groups)} failure groups")
        except Exception as e:
            print(f"\n❌ Error during v5 parsing: {e}")
            print("   Falling back to simple mode (v6 enhancements only)\n")
            # Return empty result if v5 fails
            return {
                "summary": {"error": str(e)},
                "failure_groups": [],
                "version": "6.0.0"
            }

        # Enhance with v6 intelligence
        print("🧠 Applying v6 enhancements...")
        enhanced_groups = []
        for fg in failure_groups:
            enhanced_fg = self.enhance_failure_group(fg)
            enhanced_groups.append(enhanced_fg)

        # Add correlations
        self.add_correlations(enhanced_groups)

        # Update baseline if requested
        if update_baseline:
            print("💾 Updating baseline knowledge...")
            self.update_baselines(enhanced_groups)

        # Calculate summary statistics
        total_errors = sum(fg.occurrences for fg in enhanced_groups)
        high_confidence = [fg for fg in enhanced_groups if fg.confidence_score and fg.confidence_score > 75]
        critical_impact = [fg for fg in enhanced_groups if fg.impact_metrics and fg.impact_metrics.impact_score > 75]
        anomalous = [fg for fg in enhanced_groups if fg.anomaly_status and fg.anomaly_status.classification == "anomalous"]

        # Count log files analyzed
        log_files_count = len(list(v5_analyzer.logs_dir.rglob("*.log")))

        return {
            "summary": {
                "total_log_entries": len(v5_analyzer.all_entries),
                "total_error_entries": total_errors,
                "failure_groups_count": len(enhanced_groups),
                "high_confidence_issues": len(high_confidence),
                "critical_impact_issues": len(critical_impact),
                "anomalous_patterns": len(anomalous),
                "log_files_analyzed": log_files_count
            },
            "failure_groups": [fg.to_dict() for fg in enhanced_groups],
            "version": "6.0.0",
            "enhancements": [
                "confidence_scoring",
                "impact_assessment",
                "predictive_patterns",
                "baseline_learning",
                "correlation_discovery"
            ]
        }


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Log Parser v6 - Intelligent Log Analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s /path/to/logs
  %(prog)s /path/to/logs --output analysis.json
  %(prog)s /path/to/logs --no-baseline-update
  %(prog)s /path/to/logs --baseline-dir /custom/path
        """
    )

    parser.add_argument(
        "log_directory",
        type=Path,
        help="Directory containing log files to analyze"
    )

    parser.add_argument(
        "-o", "--output",
        type=Path,
        default=Path("log_analysis_v6.json"),
        help="Output JSON file (default: log_analysis_v6.json)"
    )

    parser.add_argument(
        "--no-baseline-update",
        action="store_true",
        help="Don't update baseline with this run"
    )

    parser.add_argument(
        "--baseline-dir",
        type=str,
        help="Custom baseline directory (default: ~/.log_parser)"
    )

    args = parser.parse_args()

    # Validate log directory
    if not args.log_directory.exists():
        print(f"❌ Error: Log directory not found: {args.log_directory}", file=sys.stderr)
        sys.exit(1)

    # Run analysis
    print(f"\n🚀 Log Parser v6 - Intelligent Log Analysis")
    print(f"{'='*60}\n")

    analyzer = LogParserV6(baseline_dir=args.baseline_dir)
    results = analyzer.analyze_logs(
        args.log_directory,
        update_baseline=not args.no_baseline_update
    )

    # Write output
    print(f"\n💾 Writing analysis to {args.output}")
    with open(args.output, 'w') as f:
        json.dump(results, f, indent=2)

    # Print summary
    summary = results['summary']
    print(f"\n{'='*60}")
    print("📊 Analysis Complete")
    print(f"{'='*60}")
    print(f"  Total entries:         {summary['total_log_entries']:,}")
    print(f"  Error entries:         {summary['total_error_entries']:,}")
    print(f"  Failure groups:        {summary['failure_groups_count']}")
    print(f"  High confidence:       {summary['high_confidence_issues']} ⭐")
    print(f"  Critical impact:       {summary['critical_impact_issues']} 🔥")
    print(f"  Anomalous patterns:    {summary['anomalous_patterns']} ⚠️")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
