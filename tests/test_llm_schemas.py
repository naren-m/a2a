#!/usr/bin/env python3
"""
Test suite for LLM analysis schemas.
"""

import pytest
from pydantic import ValidationError
from llm_schemas import (
    RootCauseHypothesis,
    FailureGroupAnalysis,
    EnhancedAnalysisReport
)


def test_root_cause_hypothesis_valid():
    """Test valid RootCauseHypothesis creation."""
    hypothesis = RootCauseHypothesis(
        rank=1,
        hypothesis="API rate limiting exceeded due to burst traffic pattern",
        likelihood=85.5,
        reasoning="Error timestamps show 17.5 errors/min which exceeds typical API rate limit thresholds of 10 req/min",
        supporting_evidence=[
            "High error rate: 17.53 errors/min",
            "Error message mentions 'rate limit'",
            "Temporal clustering of errors"
        ]
    )
    assert hypothesis.rank == 1
    assert hypothesis.likelihood == 85.5
    assert len(hypothesis.supporting_evidence) == 3


def test_root_cause_hypothesis_rank_validation():
    """Test rank must be between 1-3."""
    with pytest.raises(ValidationError) as exc_info:
        RootCauseHypothesis(
            rank=0,  # Invalid: below minimum
            hypothesis="Test hypothesis with sufficient length to pass validation",
            likelihood=50.0,
            reasoning="This is a test reasoning with sufficient length to pass minimum validation requirements"
        )
    assert "rank" in str(exc_info.value)


def test_root_cause_hypothesis_string_lengths():
    """Test string length constraints."""
    # Test hypothesis too short
    with pytest.raises(ValidationError) as exc_info:
        RootCauseHypothesis(
            rank=1,
            hypothesis="Too short",  # < 20 chars
            likelihood=50.0,
            reasoning="This is a test reasoning with sufficient length to pass minimum validation requirements"
        )
    assert "hypothesis" in str(exc_info.value)

    # Test reasoning too short
    with pytest.raises(ValidationError) as exc_info:
        RootCauseHypothesis(
            rank=1,
            hypothesis="This hypothesis has sufficient length for validation",
            likelihood=50.0,
            reasoning="Too short"  # < 50 chars
        )
    assert "reasoning" in str(exc_info.value)


def test_failure_group_analysis_valid():
    """Test valid FailureGroupAnalysis creation."""
    analysis = FailureGroupAnalysis(
        failure_group_id="FG9563",
        service="kubese-admission",
        error_pattern="failed_to_get_namespace",
        executive_summary="Critical namespace access failures in kubese-admission service with 1,367 occurrences over 78 minutes. Likely caused by API rate limiting. Blocks admission control operations.",
        root_cause_hypotheses=[
            RootCauseHypothesis(
                rank=1,
                hypothesis="API rate limiting exceeded",
                likelihood=90.0,
                reasoning="High error rate of 17.53/min combined with rate limit error messages strongly suggests API throttling"
            )
        ],
        heuristic_validation={
            "confidence_score": 94.5,
            "impact_score": 84.3
        },
        raw_log_evidence=[
            "[ERROR] failed to get namespace: rate limit exceeded"
        ],
        remediation_steps=[
            "Increase API rate limits for admission controller",
            "Implement request batching to reduce API calls"
        ],
        llm_confidence=95.0
    )
    assert analysis.failure_group_id == "FG9563"
    assert len(analysis.root_cause_hypotheses) == 1
    assert analysis.llm_confidence == 95.0


def test_failure_group_analysis_min_items():
    """Test minimum item constraints."""
    # Test min root cause hypotheses
    with pytest.raises(ValidationError) as exc_info:
        FailureGroupAnalysis(
            failure_group_id="FG001",
            service="test-service",
            error_pattern="test_error",
            executive_summary="This is an executive summary with sufficient length to pass validation requirements for the test case",
            root_cause_hypotheses=[],  # Empty list, min 1 required
            heuristic_validation={},
            raw_log_evidence=["evidence"],
            remediation_steps=["step"],
            llm_confidence=50.0
        )
    assert "root_cause_hypotheses" in str(exc_info.value)


def test_enhanced_analysis_report_valid():
    """Test valid EnhancedAnalysisReport creation."""
    report = EnhancedAnalysisReport(
        metadata={
            "analysis_timestamp": "2026-02-08T22:00:00",
            "llm_provider": "ollama",
            "llm_model": "llama3.1:8b"
        },
        summary={
            "total_failure_groups": 21,
            "analyzed_groups": 5,
            "high_confidence_analyses": 4
        },
        analyses=[
            FailureGroupAnalysis(
                failure_group_id="FG001",
                service="test-service",
                error_pattern="test_error",
                executive_summary="Test executive summary with sufficient length to meet minimum validation requirements for this test case",
                root_cause_hypotheses=[
                    RootCauseHypothesis(
                        rank=1,
                        hypothesis="Test hypothesis with sufficient length",
                        likelihood=75.0,
                        reasoning="Test reasoning with sufficient length to meet minimum validation requirements"
                    )
                ],
                heuristic_validation={"score": 85.0},
                raw_log_evidence=["test evidence"],
                remediation_steps=["test step"],
                llm_confidence=80.0
            )
        ]
    )
    assert report.metadata["llm_provider"] == "ollama"
    assert len(report.analyses) == 1


def test_enhanced_analysis_report_min_analyses():
    """Test minimum analyses constraint."""
    with pytest.raises(ValidationError) as exc_info:
        EnhancedAnalysisReport(
            metadata={"test": "metadata"},
            summary={"test": "summary"},
            analyses=[]  # Empty list, min 1 required
        )
    assert "analyses" in str(exc_info.value)
