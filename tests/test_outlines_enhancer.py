#!/usr/bin/env python3
"""
Test suite for Outlines LLM enhancer.
"""

import json
import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from outlines_enhancer import OutlinesLLMEnhancer
from llm_schemas import FailureGroupAnalysis, RootCauseHypothesis


def test_enhancer_initialization_default():
    """Test enhancer initialization with default provider."""
    with patch('outlines_enhancer.LLMProviderFactory.get_provider') as mock_factory:
        mock_provider = Mock()
        mock_factory.return_value = mock_provider

        enhancer = OutlinesLLMEnhancer()

        assert enhancer.provider == mock_provider
        mock_factory.assert_called_once_with(provider_name=None, model=None)


def test_enhancer_initialization_explicit_provider():
    """Test enhancer initialization with explicit provider name."""
    with patch('outlines_enhancer.LLMProviderFactory.get_provider') as mock_factory:
        mock_provider = Mock()
        mock_factory.return_value = mock_provider

        enhancer = OutlinesLLMEnhancer(provider_name="ollama", model="llama3.1:8b")

        assert enhancer.provider == mock_provider
        mock_factory.assert_called_once_with(provider_name="ollama", model="llama3.1:8b")


def test_analyze_single_failure_group():
    """Test analyzing a single failure group."""
    mock_provider = Mock()
    mock_analysis = FailureGroupAnalysis(
        failure_group_id="FG001",
        service="test-service",
        error_pattern="test_error",
        executive_summary="Test summary with sufficient length to meet minimum validation requirements for testing purposes and demonstrating the analysis capability",
        root_cause_hypotheses=[
            RootCauseHypothesis(
                rank=1,
                hypothesis="Test hypothesis with sufficient length",
                likelihood=85.0,
                reasoning="Test reasoning with sufficient length to pass validation requirements"
            )
        ],
        heuristic_validation={"confidence": 90.0},
        raw_log_evidence=["Test log entry"],
        remediation_steps=["Fix the issue"],
        llm_confidence=85.0
    )
    mock_provider.generate_structured.return_value = mock_analysis

    with patch('outlines_enhancer.LLMProviderFactory.get_provider', return_value=mock_provider):
        enhancer = OutlinesLLMEnhancer()

        failure_group = {
            "id": "FG001",
            "service": "test-service",
            "error_pattern": "test_error",
            "occurrences": 100
        }

        raw_logs = [
            {"timestamp": "2026-02-08T10:00:00", "level": "ERROR", "message": "Test error"}
        ]

        result = enhancer.analyze_failure_group(failure_group, raw_logs)

        assert result.failure_group_id == "FG001"
        assert result.service == "test-service"
        assert len(result.root_cause_hypotheses) == 1
        mock_provider.generate_structured.assert_called_once()


def test_analyze_with_retry_on_failure():
    """Test retry logic when LLM generation fails."""
    mock_provider = Mock()

    # First call fails, second succeeds
    mock_analysis = FailureGroupAnalysis(
        failure_group_id="FG002",
        service="retry-service",
        error_pattern="retry_error",
        executive_summary="Retry test summary with sufficient length to meet minimum validation requirements for testing retry logic and error handling",
        root_cause_hypotheses=[
            RootCauseHypothesis(
                rank=1,
                hypothesis="Retry hypothesis with sufficient length",
                likelihood=80.0,
                reasoning="Retry reasoning with sufficient length to pass validation requirements"
            )
        ],
        heuristic_validation={},
        raw_log_evidence=["Retry log"],
        remediation_steps=["Retry fix"],
        llm_confidence=80.0
    )

    mock_provider.generate_structured.side_effect = [
        Exception("First attempt failed"),
        mock_analysis
    ]

    with patch('outlines_enhancer.LLMProviderFactory.get_provider', return_value=mock_provider):
        enhancer = OutlinesLLMEnhancer(max_retries=2)

        failure_group = {"id": "FG002", "service": "retry-service", "error_pattern": "retry_error"}
        raw_logs = [{"message": "Retry error"}]

        result = enhancer.analyze_failure_group(failure_group, raw_logs)

        assert result.failure_group_id == "FG002"
        assert mock_provider.generate_structured.call_count == 2


def test_analyze_exhausts_retries():
    """Test that analysis fails after exhausting retries."""
    mock_provider = Mock()
    mock_provider.generate_structured.side_effect = Exception("Persistent failure")

    with patch('outlines_enhancer.LLMProviderFactory.get_provider', return_value=mock_provider):
        enhancer = OutlinesLLMEnhancer(max_retries=2)

        failure_group = {"id": "FG003", "service": "fail-service", "error_pattern": "fail_error"}
        raw_logs = []

        with pytest.raises(Exception) as exc_info:
            enhancer.analyze_failure_group(failure_group, raw_logs)

        assert "Persistent failure" in str(exc_info.value)
        assert mock_provider.generate_structured.call_count == 2


def test_enhance_analysis_file():
    """Test enhancing analysis from file."""
    mock_provider = Mock()
    mock_analysis = FailureGroupAnalysis(
        failure_group_id="FG001",
        service="file-service",
        error_pattern="file_error",
        executive_summary="File test summary with sufficient length to meet minimum validation requirements for testing file processing and analysis workflows",
        root_cause_hypotheses=[
            RootCauseHypothesis(
                rank=1,
                hypothesis="File hypothesis with sufficient length",
                likelihood=75.0,
                reasoning="File reasoning with sufficient length to pass validation requirements"
            )
        ],
        heuristic_validation={},
        raw_log_evidence=["File log"],
        remediation_steps=["File fix"],
        llm_confidence=75.0
    )
    mock_provider.generate_structured.return_value = mock_analysis
    mock_provider.get_model_info.return_value = {"provider": "test", "model": "test-model"}

    # Create temp input file
    input_data = {
        "failure_groups": [
            {
                "id": "FG001",
                "service": "file-service",
                "error_pattern": "file_error",
                "occurrences": 50
            }
        ],
        "summary": {"total_log_entries": 1000}
    }

    with patch('outlines_enhancer.LLMProviderFactory.get_provider', return_value=mock_provider), \
         patch('outlines_enhancer.Path') as mock_path_class, \
         patch('outlines_enhancer.json.load', return_value=input_data), \
         patch('outlines_enhancer.json.dump') as mock_json_dump, \
         patch('builtins.open', create=True) as mock_open:

        mock_input_path = Mock(spec=Path)
        mock_output_path = Mock(spec=Path)
        mock_path_class.return_value = mock_output_path

        enhancer = OutlinesLLMEnhancer(top_n=1)
        result_path = enhancer.enhance_analysis_file(
            mock_input_path,
            mock_output_path,
            raw_logs_sample=[]
        )

        assert result_path == mock_output_path
        mock_json_dump.assert_called_once()


def test_enhance_analysis_respects_top_n():
    """Test that only top_n failure groups are analyzed."""
    mock_provider = Mock()
    mock_provider.get_model_info.return_value = {"provider": "test", "model": "test-model"}

    input_data = {
        "failure_groups": [
            {"id": f"FG{i:03d}", "service": f"service-{i}", "error_pattern": f"error_{i}"}
            for i in range(10)
        ],
        "summary": {"total_log_entries": 1000}
    }

    with patch('outlines_enhancer.LLMProviderFactory.get_provider', return_value=mock_provider), \
         patch('outlines_enhancer.json.load', return_value=input_data), \
         patch('outlines_enhancer.json.dump'), \
         patch('builtins.open', create=True):

        enhancer = OutlinesLLMEnhancer(top_n=3)

        # Mock analyze_failure_group to avoid actual LLM calls
        with patch.object(enhancer, 'analyze_failure_group') as mock_analyze:
            # Create a mock with all required attributes
            mock_result = Mock(spec=FailureGroupAnalysis)
            mock_result.failure_group_id = "FG001"
            mock_result.service = "test-service"
            mock_result.error_pattern = "test_error"
            mock_result.executive_summary = "Test summary"
            mock_result.root_cause_hypotheses = []
            mock_result.heuristic_validation = {"impact_score": 80.0}
            mock_result.raw_log_evidence = []
            mock_result.remediation_steps = []
            mock_result.llm_confidence = 85.0
            mock_analyze.return_value = mock_result

            enhancer.enhance_analysis_file(Path("input.json"), Path("output.json"), [])

            # Should only analyze top 3
            assert mock_analyze.call_count == 3


def test_enhance_handles_missing_raw_logs():
    """Test that enhancer handles missing raw logs gracefully."""
    mock_provider = Mock()
    mock_analysis = FailureGroupAnalysis(
        failure_group_id="FG001",
        service="no-logs-service",
        error_pattern="no_logs_error",
        executive_summary="No logs test summary with sufficient length to meet minimum validation requirements for testing scenarios without log samples",
        root_cause_hypotheses=[
            RootCauseHypothesis(
                rank=1,
                hypothesis="No logs hypothesis with sufficient length",
                likelihood=70.0,
                reasoning="No logs reasoning with sufficient length to pass validation requirements"
            )
        ],
        heuristic_validation={},
        raw_log_evidence=["Placeholder log"],
        remediation_steps=["Fix without logs"],
        llm_confidence=70.0
    )
    mock_provider.generate_structured.return_value = mock_analysis

    with patch('outlines_enhancer.LLMProviderFactory.get_provider', return_value=mock_provider):
        enhancer = OutlinesLLMEnhancer()

        failure_group = {"id": "FG001", "service": "no-logs-service", "error_pattern": "no_logs_error"}

        # No raw logs provided
        result = enhancer.analyze_failure_group(failure_group, raw_logs=[])

        assert result.failure_group_id == "FG001"
