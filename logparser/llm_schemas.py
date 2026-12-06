#!/usr/bin/env python3
"""
Pydantic schemas for structured LLM output generation.
Designed for use with Outlines library for constrained generation.
"""

from typing import List, Dict, Any
from pydantic import BaseModel, Field


class RootCauseHypothesis(BaseModel):
    """
    Represents a single root cause hypothesis for a failure pattern.

    Fields use Pydantic validation to ensure LLM generates well-formed output.
    """
    rank: int = Field(
        ...,
        ge=1,
        le=3,
        description="Priority ranking (1=highest, 3=lowest)"
    )
    hypothesis: str = Field(
        ...,
        min_length=20,
        max_length=200,
        description="Concise statement of hypothesized root cause"
    )
    likelihood: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="Confidence percentage (0-100)"
    )
    reasoning: str = Field(
        ...,
        min_length=50,
        max_length=500,
        description="Detailed explanation supporting this hypothesis"
    )
    supporting_evidence: List[str] = Field(
        default_factory=list,
        max_length=5,
        description="Key evidence points from heuristics and logs"
    )


class FailureGroupAnalysis(BaseModel):
    """
    Complete LLM analysis for a single failure group.

    Combines heuristic metrics, raw log evidence, and LLM reasoning
    to provide actionable insights.
    """
    failure_group_id: str = Field(
        ...,
        description="Unique identifier from heuristic analysis (e.g., FG9563)"
    )
    service: str = Field(
        ...,
        description="Service name where failure occurred"
    )
    error_pattern: str = Field(
        ...,
        description="Error pattern identifier"
    )
    executive_summary: str = Field(
        ...,
        min_length=100,
        max_length=400,
        description="High-level summary for stakeholders"
    )
    root_cause_hypotheses: List[RootCauseHypothesis] = Field(
        ...,
        min_length=1,
        max_length=3,
        description="Ranked list of root cause hypotheses"
    )
    heuristic_validation: Dict[str, Any] = Field(
        default_factory=dict,
        description="Key metrics from heuristic analysis for validation"
    )
    raw_log_evidence: List[str] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="Sample log entries supporting analysis"
    )
    remediation_steps: List[str] = Field(
        ...,
        min_length=1,
        max_length=5,
        description="Actionable steps to resolve the issue"
    )
    llm_confidence: float = Field(
        ...,
        ge=0.0,
        le=100.0,
        description="LLM's self-assessed confidence in this analysis"
    )


class EnhancedAnalysisReport(BaseModel):
    """
    Complete report containing all LLM-enhanced analyses.

    This is the top-level output structure.
    """
    metadata: Dict[str, Any] = Field(
        ...,
        description="Analysis metadata (timestamp, model, provider)"
    )
    summary: Dict[str, Any] = Field(
        ...,
        description="Aggregate statistics across all analyses"
    )
    analyses: List[FailureGroupAnalysis] = Field(
        ...,
        min_length=1,
        description="Individual failure group analyses"
    )
