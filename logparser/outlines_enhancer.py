#!/usr/bin/env python3
"""
Outlines-enhanced LLM analysis orchestrator.

Combines provider abstraction, rich context building, and structured
output generation for comprehensive log analysis.
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime

from llm_providers import LLMProviderFactory, LLMProvider
from llm_schemas import FailureGroupAnalysis, EnhancedAnalysisReport
from context_builder import RichContextBuilder


logger = logging.getLogger(__name__)


class OutlinesLLMEnhancer:
    """
    Main orchestrator for LLM-enhanced log analysis.

    Responsibilities:
    1. Load heuristic analysis results
    2. Build rich context for each failure group
    3. Generate structured LLM analysis using provider abstraction
    4. Handle retries and error recovery
    5. Save enhanced analysis to JSON
    """

    def __init__(
        self,
        provider_name: Optional[str] = None,
        model: Optional[str] = None,
        top_n: int = 5,
        max_retries: int = 3,
        max_log_samples: int = 5
    ):
        """
        Initialize LLM enhancer.

        Args:
            provider_name: Explicit provider ("ollama", "openai", "anthropic")
                          or None for auto-detection
            model: Model name (uses provider default if not specified)
            top_n: Number of top failure groups to analyze
            max_retries: Maximum retry attempts for failed LLM calls
            max_log_samples: Max raw log samples per failure group
        """
        self.provider = LLMProviderFactory.get_provider(
            provider_name=provider_name,
            model=model
        )
        self.top_n = top_n
        self.max_retries = max_retries
        self.context_builder = RichContextBuilder(max_log_samples=max_log_samples)

        logger.info(f"Initialized enhancer with provider: {self.provider.get_model_info()}")

    def analyze_failure_group(
        self,
        failure_group: Dict[str, Any],
        raw_logs: List[Dict[str, Any]],
        baseline_data: Optional[Dict[str, Any]] = None
    ) -> FailureGroupAnalysis:
        """
        Analyze a single failure group with LLM.

        Args:
            failure_group: Heuristic analysis for this failure group
            raw_logs: Sample log entries
            baseline_data: Optional historical baseline

        Returns:
            Structured FailureGroupAnalysis from LLM

        Raises:
            Exception: If all retry attempts fail
        """
        # Build rich prompt with context
        prompt = self.context_builder.build_analysis_prompt(
            failure_group,
            raw_logs,
            baseline_data
        )

        # Attempt generation with retries
        last_error = None
        for attempt in range(self.max_retries):
            try:
                logger.info(
                    f"Analyzing {failure_group.get('id', 'unknown')} "
                    f"(attempt {attempt + 1}/{self.max_retries})"
                )

                # Generate structured output
                analysis = self.provider.generate_structured(
                    prompt,
                    FailureGroupAnalysis
                )

                logger.info(f"Successfully analyzed {failure_group.get('id', 'unknown')}")
                return analysis

            except Exception as e:
                last_error = e
                logger.warning(
                    f"Attempt {attempt + 1} failed for "
                    f"{failure_group.get('id', 'unknown')}: {e}"
                )

                if attempt < self.max_retries - 1:
                    logger.info("Retrying...")
                    continue
                else:
                    logger.error(f"All retry attempts exhausted: {e}")
                    raise

        # Should never reach here, but for type safety
        raise last_error or Exception("Analysis failed")

    def enhance_analysis_file(
        self,
        input_file: Path,
        output_file: Path,
        raw_logs_sample: Optional[List[Dict[str, Any]]] = None
    ) -> Path:
        """
        Enhance heuristic analysis file with LLM insights.

        Args:
            input_file: Path to heuristic analysis JSON (analysis_v6.json)
            output_file: Path to save enhanced analysis
            raw_logs_sample: Optional raw log samples (if not in input file)

        Returns:
            Path to saved output file

        Raises:
            FileNotFoundError: If input file doesn't exist
            ValueError: If input file format is invalid
        """
        logger.info(f"Loading heuristic analysis from {input_file}")

        # Load heuristic analysis
        with open(input_file, 'r') as f:
            heuristic_data = json.load(f)

        # Validate input structure
        if "failure_groups" not in heuristic_data:
            raise ValueError("Input file missing 'failure_groups' field")

        failure_groups = heuristic_data["failure_groups"]
        logger.info(f"Found {len(failure_groups)} failure groups")

        # Select top N for analysis
        groups_to_analyze = failure_groups[:self.top_n]
        logger.info(f"Analyzing top {len(groups_to_analyze)} failure groups")

        # Analyze each group
        enhanced_analyses = []
        for i, fg in enumerate(groups_to_analyze, 1):
            logger.info(f"Processing group {i}/{len(groups_to_analyze)}: {fg.get('id', 'unknown')}")

            # Get raw logs for this group (simplified - use provided sample)
            fg_logs = raw_logs_sample or []

            try:
                analysis = self.analyze_failure_group(fg, fg_logs)
                enhanced_analyses.append(analysis)
            except Exception as e:
                logger.error(f"Failed to analyze {fg.get('id', 'unknown')}: {e}")
                # Continue with other groups rather than failing entirely
                continue

        # Build output structure
        output_data = self._build_output_structure(
            heuristic_data,
            enhanced_analyses
        )

        # Save to file
        logger.info(f"Saving enhanced analysis to {output_file}")
        with open(output_file, 'w') as f:
            json.dump(output_data, f, indent=2, default=str)

        logger.info(f"Enhanced analysis complete: {len(enhanced_analyses)} groups analyzed")
        return output_file

    def _build_output_structure(
        self,
        heuristic_data: Dict[str, Any],
        analyses: List[FailureGroupAnalysis]
    ) -> Dict[str, Any]:
        """
        Build output JSON structure for enhanced analysis.

        Args:
            heuristic_data: Original heuristic analysis data
            analyses: LLM-generated analyses

        Returns:
            Complete output structure
        """
        # Get provider info
        model_info = self.provider.get_model_info()

        # Build metadata
        metadata = {
            "original_analysis": str(heuristic_data.get("metadata", {}).get("analysis_file", "unknown")),
            "enhanced_at": datetime.now().isoformat(),
            "llm_provider": model_info.get("provider", "unknown"),
            "llm_model": model_info.get("model", "unknown"),
            "analysis_count": len(analyses)
        }

        # Build summary
        summary = {
            "total_log_entries": heuristic_data.get("summary", {}).get("total_log_entries", 0),
            "total_error_entries": heuristic_data.get("summary", {}).get("total_error_entries", 0),
            "failure_groups_count": heuristic_data.get("summary", {}).get("failure_groups_count", 0),
            "high_confidence_issues": sum(1 for a in analyses if a.llm_confidence >= 80),
            "critical_impact_issues": len([
                a for a in analyses
                if a.heuristic_validation.get("impact_score", 0) > 75
            ]),
            "anomalous_patterns": 0,  # Could calculate from heuristic data
            "log_files_analyzed": heuristic_data.get("summary", {}).get("log_files_analyzed", 0)
        }

        # Convert analyses to dict
        analyses_dicts = [
            self._analysis_to_dict(analysis)
            for analysis in analyses
        ]

        return {
            "metadata": metadata,
            "summary": summary,
            "llm_enhanced_analyses": analyses_dicts
        }

    def _analysis_to_dict(self, analysis: FailureGroupAnalysis) -> Dict[str, Any]:
        """Convert FailureGroupAnalysis to dict for JSON serialization."""
        return {
            "failure_group_id": analysis.failure_group_id,
            "service": analysis.service,
            "error_pattern": analysis.error_pattern,
            "executive_summary": analysis.executive_summary,
            "root_cause_hypotheses": [
                {
                    "rank": h.rank,
                    "hypothesis": h.hypothesis,
                    "likelihood": h.likelihood,
                    "reasoning": h.reasoning,
                    "supporting_evidence": h.supporting_evidence
                }
                for h in analysis.root_cause_hypotheses
            ],
            "heuristic_validation": analysis.heuristic_validation,
            "raw_log_evidence": analysis.raw_log_evidence,
            "remediation_steps": analysis.remediation_steps,
            "llm_confidence": analysis.llm_confidence,
            "model_used": self.provider.get_model_info().get("model", "unknown"),
            "generated_at": datetime.now().isoformat()
        }
