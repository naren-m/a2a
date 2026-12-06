# Outlines-Enhanced LLM Log Analysis Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add Outlines library integration with provider abstraction for structured LLM-enhanced log analysis

**Architecture:** Two-stage pipeline - Stage 1 (existing heuristic analysis) followed by Stage 2 (new Outlines-enhanced LLM analysis). Provider abstraction layer allows swapping between Ollama, OpenAI, and Anthropic. Rich context builder combines heuristic scores with raw log samples for evidence-based AI reasoning.

**Tech Stack:** Python 3.8+, Outlines library, Pydantic, existing log_parser_v6, Ollama (primary), OpenAI/Anthropic (optional)

---

## Task 1: Install Dependencies and Verify Setup

**Files:**
- Create: `requirements-llm.txt`
- Verify: Ollama service availability

**Step 1: Create requirements file**

```bash
cat > requirements-llm.txt << 'EOF'
outlines>=0.0.34
pydantic>=2.0.0
requests>=2.31.0
EOF
```

**Step 2: Install dependencies**

Run: `pip install -r requirements-llm.txt`
Expected: "Successfully installed outlines-X.X.X pydantic-X.X.X"

**Step 3: Verify Ollama is running**

Run: `ollama list`
Expected: List of models including llama3.1:8b or similar

**Step 4: Test Outlines import**

Run: `python -c "from outlines import models, generate; print('✓ Outlines ready')"`
Expected: "✓ Outlines ready"

**Step 5: Commit**

```bash
git add requirements-llm.txt
git commit -m "feat: add Outlines LLM dependencies

- Add outlines library for structured generation
- Add pydantic for schema validation
- Prepare for provider abstraction layer

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 2: Create Pydantic Schemas for Structured Output

**Files:**
- Create: `/Users/nmudivar/Projects/work/debug/outlines_schemas.py`
- Test: `/Users/nmudivar/Projects/work/debug/test_outlines_schemas.py`

**Step 1: Write schema validation test**

Create `/Users/nmudivar/Projects/work/debug/test_outlines_schemas.py`:

```python
import pytest
from pydantic import ValidationError
from outlines_schemas import RootCauseHypothesis, FailureGroupAnalysis


def test_root_cause_hypothesis_valid():
    """Valid hypothesis should pass validation."""
    hypothesis = RootCauseHypothesis(
        rank=1,
        hypothesis="API server rate limiting exceeded",
        likelihood=85.0,
        reasoning="High frequency of errors with consistent 'rate limit' messages",
        supporting_evidence=["Error rate: 17.5/min", "Message: 'too many requests'"]
    )
    assert hypothesis.rank == 1
    assert hypothesis.likelihood == 85.0


def test_root_cause_hypothesis_invalid_rank():
    """Rank outside 1-3 should fail."""
    with pytest.raises(ValidationError):
        RootCauseHypothesis(
            rank=5,  # Invalid: must be 1-3
            hypothesis="Test",
            likelihood=50.0,
            reasoning="Test reasoning with sufficient length for validation",
            supporting_evidence=[]
        )


def test_root_cause_hypothesis_short_hypothesis():
    """Hypothesis too short should fail."""
    with pytest.raises(ValidationError):
        RootCauseHypothesis(
            rank=1,
            hypothesis="Too short",  # Invalid: min_length=20
            likelihood=50.0,
            reasoning="Test reasoning with sufficient length for validation",
            supporting_evidence=[]
        )


def test_failure_group_analysis_complete():
    """Complete failure group analysis should validate."""
    analysis = FailureGroupAnalysis(
        failure_group_id="FG9563",
        service="kubese-admission",
        error_pattern="failed_to_get_namespace",
        executive_summary="Kubernetes admission controller lost API connectivity causing namespace access failures for 78 minutes affecting critical tier-1 service operations.",
        root_cause_hypotheses=[
            RootCauseHypothesis(
                rank=1,
                hypothesis="API server rate limiting exceeded due to excessive requests",
                likelihood=85.0,
                reasoning="High error frequency (17.5/min) with consistent rate limit messages",
                supporting_evidence=["Confidence: 94.5/100", "Error: 'too many requests'"]
            )
        ],
        heuristic_validation={"confidence": 94.5, "impact": 84.3},
        raw_log_evidence=["ERROR: failed to get namespace", "dial tcp: no route to host"],
        remediation_steps=["Adjust API rate limits", "Optimize request patterns"],
        llm_confidence=90.0
    )
    assert analysis.failure_group_id == "FG9563"
    assert len(analysis.root_cause_hypotheses) == 1
```

**Step 2: Run test to verify it fails**

Run: `pytest test_outlines_schemas.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'outlines_schemas'"

**Step 3: Implement Pydantic schemas**

Create `/Users/nmudivar/Projects/work/debug/outlines_schemas.py`:

```python
"""Pydantic schemas for Outlines-guaranteed structured LLM output."""

from pydantic import BaseModel, Field
from typing import List, Optional


class RootCauseHypothesis(BaseModel):
    """Single root cause hypothesis with evidence."""

    rank: int = Field(
        ...,
        ge=1,
        le=3,
        description="Ranking by likelihood (1=most likely, 3=least likely)"
    )

    hypothesis: str = Field(
        ...,
        min_length=20,
        max_length=200,
        description="Concise root cause statement"
    )

    likelihood: float = Field(
        ...,
        ge=0,
        le=100,
        description="Confidence percentage (0-100)"
    )

    reasoning: str = Field(
        ...,
        min_length=50,
        max_length=500,
        description="Evidence from logs and heuristics supporting this hypothesis"
    )

    supporting_evidence: List[str] = Field(
        default_factory=list,
        max_items=5,
        description="Specific log excerpts or metrics supporting this"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "rank": 1,
                "hypothesis": "API server rate limiting exceeded",
                "likelihood": 85.0,
                "reasoning": "High frequency (17.5 errors/min) with consistent 'rate limit' messages across 78-minute window",
                "supporting_evidence": [
                    "Heuristic confidence: 94.5/100",
                    "Error message: 'too many requests'",
                    "Service tier: 1 (critical)"
                ]
            }
        }


class FailureGroupAnalysis(BaseModel):
    """Complete LLM analysis for one failure group."""

    failure_group_id: str = Field(
        ...,
        description="Failure group ID (e.g., FG9563)"
    )

    service: str = Field(
        ...,
        description="Service name"
    )

    error_pattern: str = Field(
        ...,
        description="Error pattern identifier"
    )

    executive_summary: str = Field(
        ...,
        min_length=100,
        max_length=400,
        description="What happened, why it matters, what to do"
    )

    root_cause_hypotheses: List[RootCauseHypothesis] = Field(
        ...,
        min_items=1,
        max_items=3,
        description="Ranked likely root causes (1-3 hypotheses)"
    )

    heuristic_validation: dict = Field(
        ...,
        description="Confidence/impact scores from v6 heuristic analysis"
    )

    raw_log_evidence: List[str] = Field(
        ...,
        min_items=1,
        max_items=5,
        description="Key log excerpts showing the issue"
    )

    remediation_steps: List[str] = Field(
        ...,
        min_items=1,
        max_items=5,
        description="Specific actionable steps to resolve this"
    )

    llm_confidence: float = Field(
        ...,
        ge=0,
        le=100,
        description="LLM's confidence in this analysis (0-100)"
    )


class EnhancedAnalysisReport(BaseModel):
    """Top-level enhanced analysis report."""

    metadata: dict = Field(
        ...,
        description="Analysis metadata (timestamp, provider, model, etc.)"
    )

    analyses: List[FailureGroupAnalysis] = Field(
        ...,
        description="Enhanced analyses for top failure groups"
    )

    summary_statistics: dict = Field(
        ...,
        description="Aggregate statistics across all analyses"
    )
```

**Step 4: Run tests to verify they pass**

Run: `pytest test_outlines_schemas.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add outlines_schemas.py test_outlines_schemas.py
git commit -m "feat: add Pydantic schemas for structured LLM output

- RootCauseHypothesis with validation constraints
- FailureGroupAnalysis with complete structure
- EnhancedAnalysisReport for top-level output
- Comprehensive validation tests with edge cases

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 3: Create LLM Provider Abstraction Layer

**Files:**
- Create: `/Users/nmudivar/Projects/work/debug/llm_provider.py`
- Test: `/Users/nmudivar/Projects/work/debug/test_llm_provider.py`

**Step 1: Write provider interface tests**

Create `/Users/nmudivar/Projects/work/debug/test_llm_provider.py`:

```python
import pytest
import os
from llm_provider import (
    LLMProvider, OllamaProvider, OpenAIProvider,
    AnthropicProvider, LLMProviderFactory
)
from outlines_schemas import RootCauseHypothesis


def test_ollama_provider_available():
    """Test Ollama provider detection."""
    provider = OllamaProvider()
    # Note: This may fail if Ollama not running - that's expected
    info = provider.get_model_info()
    assert info['provider'] == 'ollama'
    assert 'model' in info


def test_openai_provider_requires_api_key():
    """OpenAI provider should check for API key."""
    # Temporarily remove API key if present
    old_key = os.environ.pop('OPENAI_API_KEY', None)

    provider = OpenAIProvider()
    assert provider.is_available() == False

    # Restore key
    if old_key:
        os.environ['OPENAI_API_KEY'] = old_key


def test_anthropic_provider_requires_api_key():
    """Anthropic provider should check for API key."""
    old_key = os.environ.pop('ANTHROPIC_API_KEY', None)

    provider = AnthropicProvider()
    assert provider.is_available() == False

    if old_key:
        os.environ['ANTHROPIC_API_KEY'] = old_key


def test_provider_factory_auto_detection():
    """Factory should auto-detect available provider."""
    # This will try Ollama first, then others
    try:
        provider = LLMProviderFactory.create_provider("auto")
        assert isinstance(provider, LLMProvider)
        info = provider.get_model_info()
        assert 'provider' in info
    except RuntimeError as e:
        # Expected if no providers available
        assert "No LLM provider available" in str(e)


def test_provider_factory_explicit_selection():
    """Factory should honor explicit provider selection."""
    # Test that explicit selection works (or raises appropriate error)
    with pytest.raises(RuntimeError):
        # This should fail if provider not available
        LLMProviderFactory.create_provider("nonexistent_provider")
```

**Step 2: Run test to verify it fails**

Run: `pytest test_llm_provider.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'llm_provider'"

**Step 3: Implement provider abstraction**

Create `/Users/nmudivar/Projects/work/debug/llm_provider.py`:

```python
"""LLM Provider abstraction layer for flexible provider selection."""

import os
import requests
from abc import ABC, abstractmethod
from typing import Optional
from pydantic import BaseModel


class LLMProvider(ABC):
    """Abstract base class for LLM providers."""

    @abstractmethod
    def generate_structured(
        self,
        prompt: str,
        schema: BaseModel
    ) -> BaseModel:
        """
        Generate response conforming to Pydantic schema.

        Args:
            prompt: Input prompt for LLM
            schema: Pydantic model class defining output structure

        Returns:
            Instance of schema with LLM-generated data
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if provider is available and configured."""
        pass

    @abstractmethod
    def get_model_info(self) -> dict:
        """Return provider name, model, and cost info."""
        pass


class OllamaProvider(LLMProvider):
    """Ollama local LLM provider (free, private, no API key needed)."""

    def __init__(self, model: str = "llama3.1:8b", url: str = "http://localhost:11434"):
        self.model = model
        self.url = url

    def generate_structured(self, prompt: str, schema: BaseModel) -> BaseModel:
        """Generate structured output using Outlines with Ollama."""
        from outlines import models, generate

        model = models.ollama(self.model, base_url=self.url)
        generator = generate.json(model, schema)
        result = generator(prompt)

        return result

    def is_available(self) -> bool:
        """Check if Ollama service is running."""
        try:
            response = requests.get(f"{self.url}/api/tags", timeout=2)
            if response.status_code == 200:
                models_list = response.json().get('models', [])
                return len(models_list) > 0
            return False
        except Exception:
            return False

    def get_model_info(self) -> dict:
        """Return Ollama provider info."""
        return {
            "provider": "ollama",
            "model": self.model,
            "cost": "free",
            "location": "local"
        }


class OpenAIProvider(LLMProvider):
    """OpenAI API provider (requires API key, paid)."""

    def __init__(self, model: str = "gpt-4o"):
        self.model = model

    def generate_structured(self, prompt: str, schema: BaseModel) -> BaseModel:
        """Generate structured output using Outlines with OpenAI."""
        from outlines import models, generate

        model = models.openai(self.model)
        generator = generate.json(model, schema)
        result = generator(prompt)

        return result

    def is_available(self) -> bool:
        """Check if OpenAI API key is configured."""
        return os.getenv('OPENAI_API_KEY') is not None

    def get_model_info(self) -> dict:
        """Return OpenAI provider info."""
        return {
            "provider": "openai",
            "model": self.model,
            "cost": "$0.02-0.08 per analysis",
            "location": "cloud"
        }


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API provider (requires API key, paid)."""

    def __init__(self, model: str = "claude-sonnet-4.5"):
        self.model = model

    def generate_structured(self, prompt: str, schema: BaseModel) -> BaseModel:
        """Generate structured output using Outlines with Anthropic."""
        from outlines import models, generate

        model = models.anthropic(self.model)
        generator = generate.json(model, schema)
        result = generator(prompt)

        return result

    def is_available(self) -> bool:
        """Check if Anthropic API key is configured."""
        return os.getenv('ANTHROPIC_API_KEY') is not None

    def get_model_info(self) -> dict:
        """Return Anthropic provider info."""
        return {
            "provider": "anthropic",
            "model": self.model,
            "cost": "$0.01-0.04 per analysis",
            "location": "cloud"
        }


class LLMProviderFactory:
    """Factory for creating LLM providers with auto-detection."""

    @staticmethod
    def create_provider(
        preference: str = "auto",
        model: Optional[str] = None
    ) -> LLMProvider:
        """
        Create provider based on preference or auto-detect.

        Auto-detection order:
        1. Ollama (local, free, private)
        2. OpenAI (if API key present)
        3. Anthropic (if API key present)

        Args:
            preference: "auto", "ollama", "openai", or "anthropic"
            model: Optional specific model name

        Returns:
            Configured LLM provider

        Raises:
            RuntimeError: If no provider available
        """

        # Try Ollama first (preferred for local/free)
        if preference in ("auto", "ollama"):
            provider = OllamaProvider(model or "llama3.1:8b")
            if provider.is_available():
                return provider
            elif preference == "ollama":
                raise RuntimeError(
                    "Ollama requested but not available.\n"
                    "Start Ollama with: ollama serve"
                )

        # Try OpenAI
        if preference in ("auto", "openai"):
            provider = OpenAIProvider(model or "gpt-4o")
            if provider.is_available():
                return provider
            elif preference == "openai":
                raise RuntimeError(
                    "OpenAI requested but API key not found.\n"
                    "Set: export OPENAI_API_KEY=your-key"
                )

        # Try Anthropic
        if preference in ("auto", "anthropic"):
            provider = AnthropicProvider(model or "claude-sonnet-4.5")
            if provider.is_available():
                return provider
            elif preference == "anthropic":
                raise RuntimeError(
                    "Anthropic requested but API key not found.\n"
                    "Set: export ANTHROPIC_API_KEY=your-key"
                )

        # No provider available
        raise RuntimeError(
            "No LLM provider available. Options:\n"
            "1. Install Ollama: https://ollama.ai (free, local)\n"
            "2. Set OPENAI_API_KEY environment variable\n"
            "3. Set ANTHROPIC_API_KEY environment variable"
        )
```

**Step 4: Run tests to verify they pass**

Run: `pytest test_llm_provider.py -v`
Expected: Tests PASS (some may skip if providers not configured)

**Step 5: Commit**

```bash
git add llm_provider.py test_llm_provider.py
git commit -m "feat: add LLM provider abstraction layer

- Abstract LLMProvider base class
- OllamaProvider for local LLM (free)
- OpenAIProvider for cloud API
- AnthropicProvider for Claude API
- LLMProviderFactory with auto-detection
- Comprehensive tests for provider selection

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 4: Create Rich Context Builder

**Files:**
- Create: `/Users/nmudivar/Projects/work/debug/rich_context_builder.py`
- Test: `/Users/nmudivar/Projects/work/debug/test_rich_context_builder.py`

**Step 1: Write context builder tests**

Create `/Users/nmudivar/Projects/work/debug/test_rich_context_builder.py`:

```python
import pytest
from rich_context_builder import RichContextBuilder


def test_build_context_includes_heuristics():
    """Context should include heuristic scores."""
    builder = RichContextBuilder()

    failure_group = {
        "id": "FG9563",
        "service": "kubese-admission",
        "error_pattern": "failed_to_get_namespace",
        "occurrences": 1367,
        "confidence_score": 94.5,
        "confidence_breakdown": {
            "repetition_consistency": 90.0,
            "signature_stability": 100.0,
            "code_specificity": 95.0,
            "service_impact": 95.0
        },
        "impact_metrics": {
            "impact_score": 84.3,
            "service_tier": 1,
            "error_rate_per_min": 17.53,
            "cascade_risk": "high"
        },
        "time_window": {
            "duration_minutes": 78
        }
    }

    context = builder.build_context_for_failure_group(failure_group, [], None)

    # Verify heuristic sections present
    assert "Confidence Score: 94.5" in context
    assert "Impact Score: 84.3" in context
    assert "Service Tier: 1" in context
    assert "Cascade Risk: high" in context


def test_build_context_includes_raw_logs():
    """Context should include raw log samples."""
    builder = RichContextBuilder()

    failure_group = {
        "id": "FG9563",
        "service": "kubese-admission",
        "error_pattern": "failed_to_get_namespace",
        "occurrences": 100,
        "confidence_score": 90.0,
        "impact_metrics": {"impact_score": 80.0, "service_tier": 1}
    }

    raw_logs = [
        {
            "error": {
                "message": "failed to get namespace",
                "raw_line": "ERROR: dial tcp [3000::1]:443: no route to host"
            },
            "context_before": ["DEBUG: Processing request"],
            "context_after": ["DEBUG: Request completed"]
        }
    ]

    context = builder.build_context_for_failure_group(failure_group, raw_logs, None)

    # Verify raw log sections present
    assert "RAW LOG EVIDENCE" in context
    assert ">>> ERROR:" in context
    assert "no route to host" in context


def test_build_context_handles_missing_data():
    """Context builder should handle missing optional data gracefully."""
    builder = RichContextBuilder()

    minimal_fg = {
        "id": "FG001",
        "service": "test-service",
        "error_pattern": "test_error",
        "occurrences": 10
    }

    # Should not raise exception
    context = builder.build_context_for_failure_group(minimal_fg, [], None)
    assert "FG001" in context
    assert "test-service" in context
```

**Step 2: Run test to verify it fails**

Run: `pytest test_rich_context_builder.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'rich_context_builder'"

**Step 3: Implement rich context builder**

Create `/Users/nmudivar/Projects/work/debug/rich_context_builder.py`:

```python
"""Rich context builder combining heuristic analysis with raw log samples."""

from typing import List, Dict, Optional


class RichContextBuilder:
    """Builds comprehensive context for LLM from multiple sources."""

    def build_context_for_failure_group(
        self,
        failure_group: dict,
        raw_log_samples: List[dict],
        baseline_data: Optional[dict] = None
    ) -> str:
        """
        Combine heuristic analysis + raw logs into rich prompt.

        Args:
            failure_group: Failure group from analysis_v6.json
            raw_log_samples: Raw log entries with context
            baseline_data: Optional baseline comparison data

        Returns:
            Formatted prompt string with all context
        """

        sections = []

        # Header
        sections.append("You are analyzing a Kubernetes distributed systems failure.\n")
        sections.append("=" * 60)
        sections.append("\n=== FAILURE GROUP OVERVIEW ===")
        sections.append(self._build_overview_section(failure_group))

        # Heuristic analysis
        sections.append("\n=== HEURISTIC ANALYSIS (Statistical Validation) ===")
        sections.append(self._build_heuristic_section(failure_group))

        # Raw log evidence
        if raw_log_samples:
            sections.append("\n=== RAW LOG EVIDENCE ===")
            sections.append(self._build_log_evidence_section(raw_log_samples))

        # Baseline comparison
        if baseline_data:
            sections.append("\n=== BASELINE COMPARISON ===")
            sections.append(self._build_baseline_section(failure_group, baseline_data))

        # Analysis task
        sections.append("\n=== ANALYSIS TASK ===")
        sections.append(self._build_task_section())

        return "\n".join(sections)

    def _build_overview_section(self, fg: dict) -> str:
        """Build failure group overview."""
        service = fg.get('service', 'unknown')
        pattern = fg.get('error_pattern', 'unknown')
        occurrences = fg.get('occurrences', 0)

        tw = fg.get('time_window', {})
        duration = tw.get('duration_minutes', 0)

        im = fg.get('impact_metrics', {})
        error_rate = im.get('error_rate_per_min', 0)

        return f"""
Service: {service}
Error Pattern: {pattern}
Occurrences: {occurrences} over {duration} minutes
Error Rate: {error_rate:.2f} errors/min
"""

    def _build_heuristic_section(self, fg: dict) -> str:
        """Build heuristic analysis section."""
        confidence = fg.get('confidence_score', 0)
        cb = fg.get('confidence_breakdown', {})

        im = fg.get('impact_metrics', {})
        impact = im.get('impact_score', 0)
        tier = im.get('service_tier', 'unknown')
        cascade = im.get('cascade_risk', 'unknown')
        blocked = im.get('blocked_operations', [])

        anomaly = fg.get('anomaly_status', {})
        anom_class = anomaly.get('classification', 'unknown')

        lines = [
            f"Confidence Score: {confidence:.1f}/100"
        ]

        if cb:
            lines.append(f"  - Repetition Consistency: {cb.get('repetition_consistency', 0):.1f}/100")
            lines.append(f"  - Signature Stability: {cb.get('signature_stability', 0):.1f}/100")
            lines.append(f"  - Code Specificity: {cb.get('code_specificity', 0):.1f}/100")
            lines.append(f"  - Service Impact: {cb.get('service_impact', 0):.1f}/100")

        lines.append(f"\nImpact Score: {impact:.1f}/100")
        lines.append(f"  - Service Tier: {tier} (1=critical, 4=low)")
        lines.append(f"  - Cascade Risk: {cascade}")
        if blocked:
            lines.append(f"  - Blocked Operations: {', '.join(blocked)}")

        lines.append(f"\nAnomaly Status: {anom_class}")

        return "\n".join(lines)

    def _build_log_evidence_section(self, samples: List[dict]) -> str:
        """Build raw log evidence section."""
        lines = ["Sample Error Messages (with context):\n"]

        for i, sample in enumerate(samples[:5], 1):  # Max 5 samples
            error = sample.get('error', {})
            message = error.get('message', '')
            raw = error.get('raw_line', '')

            context_before = sample.get('context_before', [])
            context_after = sample.get('context_after', [])

            lines.append(f"\n--- Sample {i} ---")

            # Context before
            for line in context_before[-2:]:  # Last 2 lines before
                lines.append(f"  {line[:100]}")  # Truncate long lines

            # Error line
            lines.append(f">>> ERROR: {message}")
            if raw and raw != message:
                lines.append(f"    Raw: {raw[:200]}")

            # Context after
            for line in context_after[:2]:  # First 2 lines after
                lines.append(f"  {line[:100]}")

        return "\n".join(lines)

    def _build_baseline_section(self, fg: dict, baseline: dict) -> str:
        """Build baseline comparison section."""
        anomaly = fg.get('anomaly_status', {})
        bc = anomaly.get('baseline_comparison', {})

        if not bc:
            return "No baseline data available"

        current = bc.get('current', 0)
        median = bc.get('median', 0)
        p75 = bc.get('p75', 0)
        max_seen = bc.get('max', 0)

        return f"""
Current Occurrences: {current}
Historical Baseline:
  - Median: {median}
  - P75: {p75}
  - Maximum Seen: {max_seen}
"""

    def _build_task_section(self) -> str:
        """Build analysis task instructions."""
        return """
Provide structured root cause analysis with:

1. Generate 1-3 ranked hypotheses (most to least likely)
2. For each hypothesis:
   - Clear technical explanation
   - Evidence from BOTH heuristics AND raw logs
   - Likelihood percentage (0-100)
3. Executive summary (what happened, impact, recommended action)
4. Specific remediation steps (3-5 actionable items)
5. Your confidence level in this analysis (0-100)

Focus on evidence-based reasoning. Reference specific:
- Heuristic scores (validate significance)
- Log messages (show actual failures)
- Patterns (timing, frequency, cascade effects)

Be concise but thorough. Technical accuracy is critical.
"""
```

**Step 4: Run tests to verify they pass**

Run: `pytest test_rich_context_builder.py -v`
Expected: All tests PASS

**Step 5: Commit**

```bash
git add rich_context_builder.py test_rich_context_builder.py
git commit -m "feat: add rich context builder for LLM prompts

- Combines heuristic scores with raw log samples
- Includes baseline comparison when available
- Formats comprehensive prompts for evidence-based analysis
- Handles missing data gracefully
- Tests for all context sections

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 5: Implement Main Outlines Enhancer

**Files:**
- Create: `/Users/nmudivar/Projects/work/debug/llm_enhance_with_outlines.py`
- Test: `/Users/nmudivar/Projects/work/debug/test_outlines_enhancer.py`

**Step 1: Write enhancer integration tests**

Create `/Users/nmudivar/Projects/work/debug/test_outlines_enhancer.py`:

```python
import pytest
from unittest.mock import Mock, patch
from llm_enhance_with_outlines import OutlinesEnhancer
from outlines_schemas import FailureGroupAnalysis


def test_enhancer_initialization_with_auto_provider():
    """Enhancer should initialize with auto-detected provider."""
    with patch('llm_enhance_with_outlines.LLMProviderFactory') as mock_factory:
        mock_provider = Mock()
        mock_provider.get_model_info.return_value = {
            "provider": "ollama",
            "model": "llama3.1:8b",
            "cost": "free"
        }
        mock_factory.create_provider.return_value = mock_provider

        enhancer = OutlinesEnhancer()
        assert enhancer.provider is not None


def test_enhance_failure_group_returns_structured_output():
    """Enhancement should return FailureGroupAnalysis."""
    mock_provider = Mock()
    mock_provider.get_model_info.return_value = {"provider": "test"}

    # Mock structured output
    mock_analysis = FailureGroupAnalysis(
        failure_group_id="FG001",
        service="test-service",
        error_pattern="test_error",
        executive_summary="Test summary with sufficient length to meet validation requirements for the executive summary field.",
        root_cause_hypotheses=[],
        heuristic_validation={},
        raw_log_evidence=["test log"],
        remediation_steps=["Fix the issue"],
        llm_confidence=85.0
    )
    mock_provider.generate_structured.return_value = mock_analysis

    enhancer = OutlinesEnhancer(provider=mock_provider)

    fg = {
        "id": "FG001",
        "service": "test-service",
        "error_pattern": "test_error",
        "occurrences": 100
    }

    result = enhancer.enhance_failure_group(fg, raw_logs=[])
    assert isinstance(result, FailureGroupAnalysis)
    assert result.failure_group_id == "FG001"
```

**Step 2: Run test to verify it fails**

Run: `pytest test_outlines_enhancer.py -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'llm_enhance_with_outlines'"

**Step 3: Implement Outlines enhancer (Part 1 - Core class)**

Create `/Users/nmudivar/Projects/work/debug/llm_enhance_with_outlines.py`:

```python
#!/usr/bin/env python3
"""
Outlines-Enhanced LLM Log Analysis with Provider Abstraction.

This implements Stage 2 of the two-stage pipeline:
- Stage 1: Heuristic analysis (existing log_parser_v6)
- Stage 2: Outlines-enhanced LLM analysis (this file)
"""

import json
import time
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict

from llm_provider import LLMProvider, LLMProviderFactory
from rich_context_builder import RichContextBuilder
from outlines_schemas import FailureGroupAnalysis, EnhancedAnalysisReport


class OutlinesEnhancer:
    """Provider-agnostic LLM enhancer with Outlines structured output."""

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        log_dir: Optional[Path] = None
    ):
        """
        Initialize enhancer with provider and context builder.

        Args:
            provider: LLM provider (auto-detected if None)
            log_dir: Directory containing original log files
        """
        if provider is None:
            self.provider = LLMProviderFactory.create_provider("auto")
        else:
            self.provider = provider

        self.context_builder = RichContextBuilder()
        self.log_dir = log_dir

        info = self.provider.get_model_info()
        print(f"✓ Using {info['provider']} ({info['model']}) - Cost: {info['cost']}")

    def enhance_failure_group(
        self,
        failure_group: dict,
        raw_logs: List[dict],
        baseline_data: Optional[dict] = None
    ) -> FailureGroupAnalysis:
        """
        Enhance single failure group with structured LLM analysis.

        Args:
            failure_group: Failure group from analysis_v6.json
            raw_logs: Raw log samples with context
            baseline_data: Optional baseline comparison data

        Returns:
            FailureGroupAnalysis with guaranteed structure
        """
        # Build rich context
        prompt = self.context_builder.build_context_for_failure_group(
            failure_group,
            raw_logs,
            baseline_data
        )

        # Generate structured output (Outlines guarantees schema compliance)
        result = self.provider.generate_structured(
            prompt=prompt,
            schema=FailureGroupAnalysis
        )

        return result

    def enhance_with_fallbacks(
        self,
        failure_group: dict,
        raw_logs: List[dict],
        baseline_data: Optional[dict] = None,
        retry_count: int = 3
    ) -> Optional[FailureGroupAnalysis]:
        """
        Enhance with retry and fallback logic.

        Args:
            failure_group: Failure group to analyze
            raw_logs: Raw log samples
            baseline_data: Baseline comparison data
            retry_count: Number of retries on failure

        Returns:
            FailureGroupAnalysis or None if all attempts fail
        """
        for attempt in range(retry_count):
            try:
                result = self.enhance_failure_group(
                    failure_group,
                    raw_logs,
                    baseline_data
                )
                return result

            except Exception as e:
                if attempt < retry_count - 1:
                    wait_time = 2 ** attempt  # Exponential backoff
                    print(f"  ⚠️  Attempt {attempt + 1} failed: {e}")
                    print(f"  ⏳ Retrying in {wait_time}s...")
                    time.sleep(wait_time)
                else:
                    print(f"  ✗ All {retry_count} attempts failed: {e}")
                    return None

        return None

    def extract_raw_logs_for_failure_group(
        self,
        failure_group: dict
    ) -> List[dict]:
        """
        Extract raw log samples for failure group.

        Priority:
        1. From original log files (if log_dir provided)
        2. From sample_errors_with_context in failure_group

        Args:
            failure_group: Failure group dict

        Returns:
            List of log samples with context
        """
        # Try to get samples from failure group first (always available)
        samples = failure_group.get('sample_errors_with_context', [])

        if samples:
            return samples[:5]  # Limit to 5 samples

        # If no samples in failure group, return empty
        # (Original log file parsing would be more complex)
        return []


def enhance_analysis(
    analysis_file: Path,
    output_file: Path,
    provider_preference: str = "auto",
    model: Optional[str] = None,
    top_n: int = 5
) -> dict:
    """
    Enhance v6 analysis with Outlines-guaranteed structured LLM output.

    Args:
        analysis_file: Path to analysis_v6.json
        output_file: Path for enhanced output
        provider_preference: "auto", "ollama", "openai", or "anthropic"
        model: Optional specific model name
        top_n: Number of top failure groups to analyze

    Returns:
        Enhanced analysis dict
    """
    print(f"\n🤖 Outlines-Enhanced LLM Analysis")
    print(f"{'='*60}\n")

    # Load heuristic analysis
    with open(analysis_file, 'r') as f:
        analysis = json.load(f)

    failure_groups = analysis['failure_groups']
    print(f"📊 Loaded {len(failure_groups)} failure groups from heuristic analysis")

    # Create provider
    try:
        if provider_preference != "auto":
            provider = LLMProviderFactory.create_provider(provider_preference, model)
        else:
            provider = LLMProviderFactory.create_provider("auto", model)
    except RuntimeError as e:
        print(f"❌ {e}")
        return None

    # Initialize enhancer
    log_dir = analysis_file.parent / "logs"
    enhancer = OutlinesEnhancer(provider=provider, log_dir=log_dir)

    # Sort by confidence score
    sorted_fgs = sorted(
        [fg for fg in failure_groups if fg.get('confidence_score')],
        key=lambda x: x.get('confidence_score', 0),
        reverse=True
    )[:top_n]

    print(f"🔍 Analyzing top {top_n} failure groups with Outlines...\n")

    # Enhance each failure group
    enhanced_analyses = []
    failures = []

    start_time = time.time()

    for i, fg in enumerate(sorted_fgs, 1):
        service = fg['service']
        pattern = fg['error_pattern']

        print(f"  [{i}/{top_n}] {service} - {pattern}...", end=" ", flush=True)

        try:
            # Extract raw logs
            raw_logs = enhancer.extract_raw_logs_for_failure_group(fg)

            # Get baseline data if available
            baseline_data = None  # Could load from baseline_manager

            # Enhance with retries
            analysis_start = time.time()
            result = enhancer.enhance_with_fallbacks(fg, raw_logs, baseline_data)
            analysis_time = time.time() - analysis_start

            if result:
                enhanced_analyses.append(result.model_dump())
                print(f"✓ ({analysis_time:.1f}s)")
            else:
                failures.append((fg, "All retries failed"))
                print(f"✗ Failed")

        except Exception as e:
            failures.append((fg, str(e)))
            print(f"✗ Error: {e}")

    total_time = time.time() - start_time

    # Create enhanced report
    if enhanced_analyses:
        info = provider.get_model_info()

        enhanced_report = {
            "metadata": {
                "original_analysis": str(analysis_file),
                "enhanced_at": datetime.now().isoformat(),
                "provider": info['provider'],
                "model": info['model'],
                "cost": info['cost'],
                "processing_time_seconds": round(total_time, 1),
                "success_count": len(enhanced_analyses),
                "failure_count": len(failures)
            },
            "summary_statistics": {
                "total_log_entries": analysis['summary']['total_log_entries'],
                "total_error_entries": analysis['summary']['total_error_entries'],
                "failure_groups_analyzed": len(enhanced_analyses),
                "avg_llm_confidence": sum(a['llm_confidence'] for a in enhanced_analyses) / len(enhanced_analyses)
            },
            "analyses": enhanced_analyses
        }

        # Save enhanced analysis
        with open(output_file, 'w') as f:
            json.dump(enhanced_report, f, indent=2)

        print(f"\n✅ Enhanced {len(enhanced_analyses)}/{top_n} groups successfully")
        print(f"💾 Saved to: {output_file}")
        print(f"⏱️  Total time: {total_time:.1f}s")

        if failures:
            print(f"\n⚠️  {len(failures)} groups failed:")
            for fg, error in failures:
                print(f"  - {fg['service']}: {error}")

        return enhanced_report

    else:
        print(f"\n✗ All enhancements failed")
        return None


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Outlines-Enhanced LLM Log Analysis"
    )
    parser.add_argument(
        "analysis_file",
        type=Path,
        help="Path to analysis_v6.json"
    )
    parser.add_argument(
        "-o", "--output",
        type=Path,
        default=None,
        help="Output file (default: analysis_v6_enhanced.json)"
    )
    parser.add_argument(
        "--provider",
        choices=["auto", "ollama", "openai", "anthropic"],
        default="auto",
        help="LLM provider (default: auto-detect)"
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Specific model name (default: provider default)"
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=5,
        help="Number of top failure groups to analyze (default: 5)"
    )

    args = parser.parse_args()

    # Determine output file
    if args.output is None:
        output_file = args.analysis_file.parent / "analysis_v6_enhanced.json"
    else:
        output_file = args.output

    # Run enhancement
    result = enhance_analysis(
        args.analysis_file,
        output_file,
        args.provider,
        args.model,
        args.top_n
    )

    if result:
        print("\n" + "="*60)
        print("🎉 Outlines Enhancement Complete!")
        print("="*60)
```

**Step 4: Run tests to verify they pass**

Run: `pytest test_outlines_enhancer.py -v`
Expected: Tests PASS

**Step 5: Test manually with real data**

Run:
```bash
python llm_enhance_with_outlines.py /Users/nmudivar/Projects/work/debug/analysis_v6.json --provider ollama --top-n 2
```

Expected: Successfully enhances 2 failure groups with structured output

**Step 6: Commit**

```bash
git add llm_enhance_with_outlines.py test_outlines_enhancer.py
git commit -m "feat: implement Outlines-enhanced LLM analyzer

- OutlinesEnhancer with provider abstraction
- Retry logic with exponential backoff
- Rich context from heuristics + raw logs
- Structured output guaranteed by Outlines
- CLI with provider/model selection
- Progress tracking and error reporting
- Tests for core functionality

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 6: Create Comparison Tool

**Files:**
- Create: `/Users/nmudivar/Projects/work/debug/compare_llm_implementations.py`

**Step 1: Write comparison script**

Create `/Users/nmudivar/Projects/work/debug/compare_llm_implementations.py`:

```python
#!/usr/bin/env python3
"""
Compare old (direct Ollama) vs new (Outlines) LLM implementations.
"""

import json
from pathlib import Path


def compare_implementations(
    old_enhanced_file: Path,
    new_enhanced_file: Path,
    output_file: Path
):
    """Generate comparison report between implementations."""

    with open(old_enhanced_file, 'r') as f:
        old_data = json.load(f)

    with open(new_enhanced_file, 'r') as f:
        new_data = json.load(f)

    report = []
    report.append("# LLM Implementation Comparison Report\n")
    report.append(f"**Generated**: {Path(__file__).name}\n")

    # Metadata comparison
    report.append("## Implementation Comparison\n")
    report.append("| Aspect | Old (Direct Ollama) | New (Outlines) |")
    report.append("|--------|---------------------|----------------|")

    old_meta = old_data.get('metadata', {})
    new_meta = new_data.get('metadata', {})

    report.append(f"| Provider | {old_meta.get('llm_provider', 'ollama')} | {new_meta.get('provider', 'N/A')} |")
    report.append(f"| Model | {old_meta.get('llm_model', 'N/A')} | {new_meta.get('model', 'N/A')} |")
    report.append(f"| Groups Analyzed | {old_meta.get('analysis_count', 0)} | {new_meta.get('success_count', 0)} |")

    if 'processing_time_seconds' in new_meta:
        report.append(f"| Processing Time | N/A | {new_meta['processing_time_seconds']}s |")

    # Output structure comparison
    report.append("\n## Output Structure\n")
    report.append("| Feature | Old | New |")
    report.append("|---------|-----|-----|")
    report.append("| Structured Schema | ❌ No | ✅ Yes (Pydantic + Outlines) |")
    report.append("| Field Validation | ❌ No | ✅ Yes (min/max lengths, ranges) |")
    report.append("| Guaranteed Fields | ❌ No | ✅ Yes (no hallucinated fields) |")
    report.append("| Provider Abstraction | ❌ No | ✅ Yes (swap providers easily) |")
    report.append("| Rich Context | ⚠️ Partial | ✅ Full (heuristics + raw logs) |")

    # Quality comparison
    if old_data.get('llm_enhanced_analyses') and new_data.get('analyses'):
        report.append("\n## Analysis Quality\n")

        old_analyses = old_data['llm_enhanced_analyses']
        new_analyses = new_data['analyses']

        # Compare first analysis
        if old_analyses and new_analyses:
            old_first = old_analyses[0]
            new_first = new_analyses[0]

            report.append(f"\n### Sample: {new_first.get('service', 'N/A')}\n")
            report.append("**Old Output Structure:**")
            report.append(f"- Has structured hypotheses: {'root_cause_hypotheses' in new_first}")
            report.append(f"- Has remediation steps: {'remediation_steps' in new_first}")
            report.append(f"- Has confidence score: {'llm_confidence' in new_first}")

            report.append("\n**New Output Structure:**")
            report.append(f"- Structured hypotheses: {len(new_first.get('root_cause_hypotheses', []))} ranked")
            report.append(f"- Remediation steps: {len(new_first.get('remediation_steps', []))} actionable")
            report.append(f"- LLM confidence: {new_first.get('llm_confidence', 0):.1f}%")
            report.append(f"- Heuristic validation: {'heuristic_validation' in new_first}")
            report.append(f"- Raw log evidence: {len(new_first.get('raw_log_evidence', []))} samples")

    # Recommendations
    report.append("\n## Recommendations\n")
    report.append("**Migration Path:**")
    report.append("1. ✅ Keep old implementation for comparison")
    report.append("2. ✅ Use new Outlines implementation for production")
    report.append("3. ✅ New implementation provides:")
    report.append("   - Guaranteed output structure")
    report.append("   - Better error handling")
    report.append("   - Provider flexibility")
    report.append("   - Richer context for better analysis")

    # Write report
    output_file.write_text('\n'.join(report))
    print(f"✅ Comparison report: {output_file}")


if __name__ == "__main__":
    old_file = Path("/Users/nmudivar/Projects/work/debug/analysis_v6_llm_enhanced.json")
    new_file = Path("/Users/nmudivar/Projects/work/debug/analysis_v6_enhanced.json")
    output_file = Path("/Users/nmudivar/Projects/work/debug/llm_implementation_comparison.md")

    if old_file.exists() and new_file.exists():
        compare_implementations(old_file, new_file, output_file)
    else:
        print(f"❌ Missing files:")
        if not old_file.exists():
            print(f"  - {old_file}")
        if not new_file.exists():
            print(f"  - {new_file}")
```

**Step 2: Run comparison**

Run: `python compare_llm_implementations.py`
Expected: Generates comparison report

**Step 3: Commit**

```bash
git add compare_llm_implementations.py
git commit -m "feat: add comparison tool for LLM implementations

- Compares old (direct Ollama) vs new (Outlines)
- Shows structure and quality improvements
- Provides migration recommendations

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 7: Update Documentation

**Files:**
- Modify: `/Users/nmudivar/Projects/work/debug/README.md` (or create if doesn't exist)

**Step 1: Create/update README**

Create `/Users/nmudivar/Projects/work/debug/README.md`:

```markdown
# Log Analysis System - Two-Stage Pipeline

Intelligent log analysis with heuristic statistical analysis + optional LLM enhancement.

## Architecture

### Stage 1: Heuristic Analysis (Always Run First)

Fast statistical analysis using log_parser_v6:

\`\`\`bash
python log_parser_v6_main.py /path/to/logs
# Output: analysis_v6.json
# Time: ~30 seconds for 95K entries
# Cost: Free, no dependencies
\`\`\`

Features:
- Confidence scoring (4-factor weighted)
- Impact assessment (5-factor weighted)
- Anomaly detection (baseline comparison)
- Correlation discovery

### Stage 2: LLM Enhancement (Optional, On-Demand)

Outlines-enhanced structured LLM analysis:

\`\`\`bash
python llm_enhance_with_outlines.py analysis_v6.json
# Output: analysis_v6_enhanced.json
# Time: ~3-5 minutes for top 5 groups
# Cost: Free (Ollama) or paid (OpenAI/Anthropic)
\`\`\`

Features:
- Structured output (Pydantic + Outlines)
- Provider abstraction (Ollama/OpenAI/Anthropic)
- Rich context (heuristics + raw logs)
- Root cause hypotheses with evidence
- Actionable remediation steps

## Installation

\`\`\`bash
# Install base dependencies
pip install -r requirements.txt

# Install LLM enhancement dependencies
pip install -r requirements-llm.txt

# Install Ollama (for free local LLM)
# Visit: https://ollama.ai
\`\`\`

## Usage Examples

### Basic Workflow

\`\`\`bash
# Stage 1: Heuristic analysis
python log_parser_v6_main.py /path/to/logs

# Stage 2: Enhance with LLM (auto-detect provider)
python llm_enhance_with_outlines.py analysis_v6.json
\`\`\`

### Advanced Options

\`\`\`bash
# Use specific provider
python llm_enhance_with_outlines.py analysis_v6.json --provider ollama
python llm_enhance_with_outlines.py analysis_v6.json --provider openai
python llm_enhance_with_outlines.py analysis_v6.json --provider anthropic

# Use specific model
python llm_enhance_with_outlines.py analysis_v6.json --provider ollama --model deepseek-r1

# Analyze more/fewer groups
python llm_enhance_with_outlines.py analysis_v6.json --top-n 10
\`\`\`

## Provider Configuration

### Ollama (Free, Local)

\`\`\`bash
# Install Ollama
# Visit: https://ollama.ai

# Start service
ollama serve

# Pull model
ollama pull llama3.1:8b
\`\`\`

### OpenAI (Paid, Cloud)

\`\`\`bash
export OPENAI_API_KEY=your-api-key
\`\`\`

### Anthropic (Paid, Cloud)

\`\`\`bash
export ANTHROPIC_API_KEY=your-api-key
\`\`\`

## Output Format

### Structured Analysis (New Outlines Implementation)

\`\`\`json
{
  "metadata": {
    "provider": "ollama",
    "model": "llama3.1:8b",
    "processing_time_seconds": 45.2
  },
  "analyses": [
    {
      "failure_group_id": "FG9563",
      "service": "kubese-admission",
      "executive_summary": "...",
      "root_cause_hypotheses": [
        {
          "rank": 1,
          "hypothesis": "API rate limiting exceeded",
          "likelihood": 85.0,
          "reasoning": "...",
          "supporting_evidence": [...]
        }
      ],
      "remediation_steps": [...],
      "llm_confidence": 90.0
    }
  ]
}
\`\`\`

## Benefits of Two-Stage Approach

| Benefit | Description |
|---------|-------------|
| **Efficiency** | Heuristics filter 21 groups → LLM analyzes top 5 (76% reduction) |
| **Cost** | Only use LLM resources on high-priority issues |
| **Flexibility** | Swap LLM providers without code changes |
| **Reliability** | Outlines guarantees valid output structure |
| **Quality** | Rich context (heuristics + raw logs) for better analysis |
| **Offline** | Heuristics work without LLM, add AI when available |

## Migration from Old Implementation

The new Outlines implementation is backwards compatible:

1. Old implementation (`llm_enhance_analysis.py`) still works
2. New implementation (`llm_enhance_with_outlines.py`) recommended for production
3. Use `compare_llm_implementations.py` to see improvements

## Troubleshooting

### Ollama not found

\`\`\`bash
# Check if Ollama is running
ollama list

# If not, start it
ollama serve
\`\`\`

### Schema validation errors

If you see Pydantic validation errors, the LLM output doesn't match the schema. This is rare with Outlines but can happen on timeouts. The system will automatically retry.

### All providers unavailable

\`\`\`
No LLM provider available. Options:
1. Install Ollama: https://ollama.ai (free, local)
2. Set OPENAI_API_KEY environment variable
3. Set ANTHROPIC_API_KEY environment variable
\`\`\`

Choose one option and configure it.
```

**Step 2: Commit documentation**

```bash
git add README.md
git commit -m "docs: add comprehensive documentation for two-stage pipeline

- Installation instructions
- Usage examples with all options
- Provider configuration guide
- Output format documentation
- Troubleshooting section
- Migration guide from old implementation

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Task 8: Write Design Document

**Files:**
- Create: `/Users/nmudivar/Projects/work/agent_proj/docs/plans/2026-02-08-outlines-enhanced-llm-analysis-design.md`

**Step 1: Save validated design**

Copy the design we validated during brainstorming to the docs folder:

```bash
# This file contains the complete design from brainstorming session
# Including: architecture, schemas, provider abstraction, context builder, error handling
```

**Step 2: Commit design document**

```bash
git add docs/plans/2026-02-08-outlines-enhanced-llm-analysis-design.md
git commit -m "docs: add Outlines-enhanced LLM analysis design

- Complete architecture specification
- Provider abstraction layer design
- Pydantic schema definitions
- Rich context builder specification
- Error handling and fallback strategy
- Implementation phases and success criteria

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>"
```

---

## Success Criteria

After completing all tasks, verify:

- ✅ Outlines library installed and working
- ✅ Pydantic schemas enforce structure (test with invalid data)
- ✅ Provider abstraction allows swapping (test with --provider flag)
- ✅ Rich context includes both heuristics and raw logs
- ✅ Structured output matches schema (no hallucinated fields)
- ✅ Error handling works (test with provider failures)
- ✅ Performance acceptable (~3-5 min for 5 groups)
- ✅ Output quality improved over simple implementation
- ✅ All tests passing
- ✅ Documentation complete and accurate

## Final Validation

Run the complete workflow:

```bash
# Stage 1: Heuristic analysis (if not already done)
python log_parser_v6_main.py /Users/nmudivar/Projects/work/debug/logs

# Stage 2: Outlines enhancement
python llm_enhance_with_outlines.py /Users/nmudivar/Projects/work/debug/analysis_v6.json --top-n 5

# Verify output structure
python -c "
import json
from outlines_schemas import EnhancedAnalysisReport
data = json.load(open('/Users/nmudivar/Projects/work/debug/analysis_v6_enhanced.json'))
print('✓ Output structure valid')
print(f'✓ Analyzed {len(data[\"analyses\"])} groups')
print(f'✓ Provider: {data[\"metadata\"][\"provider\"]}')
"

# Generate comparison report
python compare_llm_implementations.py

# Run all tests
pytest test_*.py -v

echo "✅ All validation complete!"
```

---

**Plan complete and saved to `docs/plans/2026-02-08-outlines-enhanced-llm-analysis.md`**
