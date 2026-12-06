#!/usr/bin/env python3
"""
Test suite for rich context builder.
"""

import pytest
from context_builder import RichContextBuilder


def test_context_builder_initialization():
    """Test RichContextBuilder initialization."""
    builder = RichContextBuilder()
    assert builder is not None


def test_build_context_minimal():
    """Test building context with minimal failure group data."""
    builder = RichContextBuilder()

    failure_group = {
        "id": "FG001",
        "service": "test-service",
        "error_pattern": "test_error",
        "occurrences": 10,
        "confidence_score": 85.0,
        "impact_metrics": {
            "impact_score": 70.0,
            "error_rate_per_min": 2.5
        }
    }

    raw_logs = [
        {"timestamp": "2026-02-08T10:00:00", "level": "ERROR", "message": "Test error occurred"},
        {"timestamp": "2026-02-08T10:01:00", "level": "ERROR", "message": "Test error occurred again"}
    ]

    context = builder.build_context_for_failure_group(failure_group, raw_logs)

    # Verify context contains key sections
    assert "FG001" in context
    assert "test-service" in context
    assert "test_error" in context
    assert "10" in context
    assert "85.0" in context or "85.0/100" in context
    assert "70.0" in context or "70.0/100" in context
    assert "2.5" in context or "2.50" in context

    # Verify raw logs included
    assert "Test error occurred" in context
    assert "2026-02-08T10:00:00" in context


def test_build_context_with_baseline():
    """Test building context with baseline data for anomaly detection."""
    builder = RichContextBuilder()

    failure_group = {
        "id": "FG002",
        "service": "api-service",
        "error_pattern": "timeout",
        "occurrences": 50,
        "confidence_score": 90.0,
        "anomaly_status": {
            "classification": "anomalous",
            "severity": "high",
            "baseline_comparison": {
                "current": 50,
                "median": 10,
                "p75": 15,
                "max": 20
            }
        }
    }

    raw_logs = [
        {"timestamp": "2026-02-08T10:00:00", "level": "ERROR", "message": "Request timeout"}
    ]

    baseline_data = {
        "median_occurrences": 10,
        "p75_occurrences": 15,
        "typical_error_rate": 1.5
    }

    context = builder.build_context_for_failure_group(
        failure_group,
        raw_logs,
        baseline_data
    )

    # Verify anomaly information included
    assert "Anomalous" in context
    assert "High" in context or "high" in context
    assert "Current" in context and "50" in context
    assert "Median" in context and "10" in context

    # Verify baseline context
    assert "Baseline Data" in context or "Historical" in context


def test_build_context_with_correlations():
    """Test building context with correlation data."""
    builder = RichContextBuilder()

    failure_group = {
        "id": "FG003",
        "service": "db-service",
        "error_pattern": "connection_failed",
        "occurrences": 100,
        "confidence_score": 95.0,
        "correlations": [
            {
                "related_pattern": "network_error",
                "correlation_strength": 0.85,
                "temporal_offset_minutes": 2
            }
        ]
    }

    raw_logs = [
        {"timestamp": "2026-02-08T10:00:00", "level": "ERROR", "message": "DB connection failed"}
    ]

    context = builder.build_context_for_failure_group(failure_group, raw_logs)

    # Verify correlation information included
    assert "Correlation" in context or "Related" in context
    assert "network_error" in context


def test_build_context_with_blocked_operations():
    """Test building context with blocked operations data."""
    builder = RichContextBuilder()

    failure_group = {
        "id": "FG004",
        "service": "auth-service",
        "error_pattern": "auth_failed",
        "occurrences": 200,
        "confidence_score": 92.0,
        "impact_metrics": {
            "impact_score": 88.0,
            "error_rate_per_min": 10.5,
            "blocked_operations": ["login", "signup", "password_reset"],
            "cascade_risk": "high"
        }
    }

    raw_logs = [
        {"timestamp": "2026-02-08T10:00:00", "level": "ERROR", "message": "Authentication failed"}
    ]

    context = builder.build_context_for_failure_group(failure_group, raw_logs)

    # Verify blocked operations included
    assert "Blocked Operations" in context
    assert "login" in context
    assert "signup" in context
    assert "password_reset" in context
    assert "Cascade Risk" in context and ("High" in context or "high" in context)


def test_build_context_truncates_long_logs():
    """Test that context builder truncates excessive log entries."""
    builder = RichContextBuilder(max_log_samples=3)

    failure_group = {
        "id": "FG005",
        "service": "test-service",
        "error_pattern": "test_error",
        "occurrences": 100
    }

    # Provide 10 log entries but expect only 3 in context
    raw_logs = [
        {"timestamp": f"2026-02-08T10:0{i}:00", "level": "ERROR", "message": f"Error {i}"}
        for i in range(10)
    ]

    context = builder.build_context_for_failure_group(failure_group, raw_logs)

    # Verify truncation message or limited samples
    assert "Error 0" in context
    assert "Error 1" in context
    assert "Error 2" in context
    # Should not include all 10
    assert context.count("ERROR") <= 5  # Allow some margin


def test_build_context_formats_for_llm():
    """Test that context is formatted with clear sections for LLM parsing."""
    builder = RichContextBuilder()

    failure_group = {
        "id": "FG006",
        "service": "payment-service",
        "error_pattern": "payment_declined",
        "occurrences": 75,
        "confidence_score": 87.5,
        "impact_metrics": {
            "impact_score": 82.0,
            "service_tier": 1
        }
    }

    raw_logs = [
        {"timestamp": "2026-02-08T10:00:00", "level": "ERROR", "message": "Payment declined"}
    ]

    context = builder.build_context_for_failure_group(failure_group, raw_logs)

    # Verify clear section headers
    assert "## " in context or "==" in context or "---" in context

    # Verify structured format
    lines = context.split('\n')
    assert len(lines) > 5  # Should have multiple sections


def test_build_context_handles_missing_fields():
    """Test that builder handles missing optional fields gracefully."""
    builder = RichContextBuilder()

    # Minimal failure group with only required fields
    failure_group = {
        "id": "FG007",
        "service": "minimal-service",
        "error_pattern": "minimal_error"
    }

    raw_logs = []

    # Should not raise exception
    context = builder.build_context_for_failure_group(failure_group, raw_logs)

    assert "FG007" in context
    assert "minimal-service" in context
    assert "minimal_error" in context


def test_build_analysis_prompt():
    """Test building complete analysis prompt with instructions."""
    builder = RichContextBuilder()

    failure_group = {
        "id": "FG008",
        "service": "test-service",
        "error_pattern": "test_error",
        "occurrences": 50
    }

    raw_logs = [
        {"timestamp": "2026-02-08T10:00:00", "level": "ERROR", "message": "Test error"}
    ]

    prompt = builder.build_analysis_prompt(failure_group, raw_logs)

    # Verify prompt includes instructions for LLM
    assert "analyze" in prompt.lower() or "analysis" in prompt.lower()
    assert "root cause" in prompt.lower()

    # Verify context is included
    assert "FG008" in prompt
    assert "test-service" in prompt
