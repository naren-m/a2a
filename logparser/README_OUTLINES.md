# Outlines-Enhanced LLM Log Analysis

Complete implementation of structured LLM analysis using Outlines library for constrained generation.

## Overview

This implementation enhances the heuristic log analysis (log_parser_v6) with LLM-powered root cause analysis using:

- **Provider Abstraction**: Support for Ollama, OpenAI, and Anthropic
- **Structured Output**: Pydantic schemas with Outlines for validation
- **Rich Context**: Combines heuristic metrics with raw log samples
- **Retry Logic**: Robust error handling with configurable retries

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   Heuristic Analysis (v6)                   │
│  • Confidence scoring   • Impact assessment                 │
│  • Anomaly detection   • Correlation discovery              │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              Rich Context Builder                           │
│  Combines: heuristics + raw logs + baseline data            │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              LLM Provider Factory                           │
│  Auto-detection: Ollama → OpenAI → Anthropic                │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              Outlines Generator                             │
│  Constrained generation with Pydantic schemas                │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              Structured Analysis Output                     │
│  • Root cause hypotheses (ranked)                           │
│  • Executive summaries   • Remediation steps                │
│  • Supporting evidence   • Confidence scores                │
└─────────────────────────────────────────────────────────────┘
```

## Components

### 1. Pydantic Schemas (`llm_schemas.py`)

Defines structured output format with validation:

```python
from llm_schemas import (
    RootCauseHypothesis,
    FailureGroupAnalysis,
    EnhancedAnalysisReport
)

# Each hypothesis has:
# - rank (1-3)
# - hypothesis (20-200 chars)
# - likelihood (0-100)
# - reasoning (50-500 chars)
# - supporting_evidence (up to 5 items)
```

**Key Features:**
- Field validation (lengths, ranges, types)
- Designed for Outlines constrained generation
- Comprehensive analysis structure

**Tests:** `tests/test_llm_schemas.py` (7 tests)

### 2. LLM Provider Abstraction (`llm_providers.py`)

Unified interface for multiple LLM providers:

```python
from llm_providers import LLMProviderFactory

# Auto-detect best available provider
provider = LLMProviderFactory.get_provider()

# Or specify explicitly
provider = LLMProviderFactory.get_provider(
    provider_name="ollama",
    model="llama3.1:8b"
)

# Generate structured output
result = provider.generate_structured(prompt, FailureGroupAnalysis)
```

**Supported Providers:**
- **Ollama**: Local models (free, no API key needed)
- **OpenAI**: GPT-4, GPT-3.5-turbo
- **Anthropic**: Claude models (placeholder, implementation pending)

**Fallback Chain:** Ollama → OpenAI → Anthropic

**Tests:** `tests/test_llm_providers.py` (16 tests)

### 3. Rich Context Builder (`context_builder.py`)

Combines heuristic analysis with raw logs:

```python
from context_builder import RichContextBuilder

builder = RichContextBuilder(max_log_samples=5)

# Build context for LLM prompt
context = builder.build_context_for_failure_group(
    failure_group,      # Heuristic analysis results
    raw_log_samples,    # Actual log entries
    baseline_data       # Optional historical baseline
)

# Or build complete analysis prompt
prompt = builder.build_analysis_prompt(
    failure_group,
    raw_log_samples,
    baseline_data
)
```

**Context Sections:**
1. Failure group overview (service, pattern, occurrences)
2. Heuristic metrics (confidence scores, breakdown)
3. Impact analysis (error rates, blocked ops, cascade risk)
4. Anomaly status (baseline comparison)
5. Correlations (temporal relationships)
6. Raw log evidence (sample entries)

**Tests:** `tests/test_context_builder.py` (9 tests)

### 4. Outlines Enhancer (`outlines_enhancer.py`)

Main orchestrator bringing everything together:

```python
from outlines_enhancer import OutlinesLLMEnhancer

# Initialize with auto-detected provider
enhancer = OutlinesLLMEnhancer(
    top_n=5,              # Analyze top 5 failure groups
    max_retries=3,        # Retry failed LLM calls
    max_log_samples=5     # Max raw logs per group
)

# Enhance heuristic analysis file
enhancer.enhance_analysis_file(
    input_file=Path("analysis_v6.json"),
    output_file=Path("analysis_v6_outlines_enhanced.json"),
    raw_logs_sample=raw_logs
)
```

**Features:**
- Provider auto-detection and fallback
- Configurable retry logic
- Batch processing with top_n filtering
- Rich error handling and logging
- Structured JSON output

**Tests:** `tests/test_outlines_enhancer.py` (8 tests)

## Installation

### Dependencies

```bash
# Activate virtual environment
source venv/bin/activate

# Install required packages
pip install outlines pydantic ollama requests
```

### Ollama Setup (Recommended)

```bash
# Start Ollama service
ollama serve

# Pull model (one-time)
ollama pull llama3.1:8b
```

### Optional: OpenAI Setup

```bash
# Set API key
export OPENAI_API_KEY=your-api-key-here

# Install OpenAI package
pip install openai
```

## Usage

### Basic Usage

```python
#!/usr/bin/env python3
from pathlib import Path
from outlines_enhancer import OutlinesLLMEnhancer

# Initialize enhancer (auto-detects Ollama)
enhancer = OutlinesLLMEnhancer(
    top_n=5,          # Analyze top 5 failure groups
    max_retries=3     # Retry logic
)

# Enhance analysis
enhancer.enhance_analysis_file(
    input_file=Path("analysis_v6.json"),
    output_file=Path("analysis_v6_outlines_enhanced.json"),
    raw_logs_sample=[]  # Optional raw log samples
)
```

### Advanced Usage

```python
# Explicit provider selection
from outlines_enhancer import OutlinesLLMEnhancer

enhancer = OutlinesLLMEnhancer(
    provider_name="openai",
    model="gpt-4",
    top_n=10,
    max_retries=5,
    max_log_samples=10
)

# Analyze single failure group
from context_builder import RichContextBuilder

failure_group = {...}  # From heuristic analysis
raw_logs = [...]       # Sample log entries

analysis = enhancer.analyze_failure_group(
    failure_group,
    raw_logs,
    baseline_data=None
)

print(f"Failure Group: {analysis.failure_group_id}")
print(f"Service: {analysis.service}")
print(f"Executive Summary: {analysis.executive_summary}")
print(f"Root Causes: {len(analysis.root_cause_hypotheses)}")
print(f"Remediation Steps: {len(analysis.remediation_steps)}")
print(f"LLM Confidence: {analysis.llm_confidence}/100")
```

## Output Format

The enhanced analysis produces structured JSON:

```json
{
  "metadata": {
    "original_analysis": "analysis_v6.json",
    "enhanced_at": "2026-02-08T22:00:00",
    "llm_provider": "ollama",
    "llm_model": "llama3.1:8b",
    "analysis_count": 5
  },
  "summary": {
    "total_log_entries": 95762,
    "total_error_entries": 3620,
    "failure_groups_count": 21,
    "high_confidence_issues": 4,
    "critical_impact_issues": 1
  },
  "llm_enhanced_analyses": [
    {
      "failure_group_id": "FG9563",
      "service": "kubese-admission",
      "error_pattern": "failed_to_get_namespace",
      "executive_summary": "Critical namespace access failures...",
      "root_cause_hypotheses": [
        {
          "rank": 1,
          "hypothesis": "API rate limiting exceeded",
          "likelihood": 95.0,
          "reasoning": "High error rate combined with...",
          "supporting_evidence": [
            "Error rate: 17.53/min",
            "Rate limit error messages",
            "Temporal clustering"
          ]
        }
      ],
      "heuristic_validation": {
        "confidence_score": 94.5,
        "impact_score": 84.3
      },
      "raw_log_evidence": [...],
      "remediation_steps": [
        "Increase API rate limits",
        "Implement request batching"
      ],
      "llm_confidence": 95.0
    }
  ]
}
```

## Comparison with Simple LLM

Use the comparison tool to analyze improvements:

```bash
python compare_implementations.py \
  /path/to/analysis_v6_llm_enhanced.json \
  /path/to/analysis_v6_outlines_enhanced.json
```

**Key Improvements:**
1. ✅ Structured output with Pydantic schemas
2. ✅ Provider abstraction (Ollama/OpenAI/Anthropic)
3. ✅ Rich context combining heuristics + raw logs
4. ✅ Ranked root cause hypotheses
5. ✅ Validation via Outlines library
6. ✅ Executive summaries for stakeholders
7. ✅ Actionable remediation steps
8. ✅ LLM self-confidence scoring
9. ✅ Supporting evidence from multiple sources
10. ✅ Retry logic and error handling

## Testing

Run all tests:

```bash
# All tests
pytest tests/ -v

# Specific test suites
pytest tests/test_llm_schemas.py -v        # 7 tests
pytest tests/test_llm_providers.py -v      # 16 tests
pytest tests/test_context_builder.py -v    # 9 tests
pytest tests/test_outlines_enhancer.py -v  # 8 tests

# Total: 40 new tests (all passing)
```

## Performance

**Typical Performance:**
- Heuristic Analysis (v6): ~30 seconds for 95K log entries
- LLM Enhancement: ~2-3 minutes for top 5 failure groups
- Provider: Ollama (local, free)
- Model: llama3.1:8b

**Resource Usage:**
- Memory: ~500MB for Ollama
- Token usage: ~2-5K tokens per failure group
- Cost: Free with Ollama, ~$0.01-0.05 per group with OpenAI

## Best Practices

1. **Always run heuristics first**: Filter thousands of logs to ~20 groups
2. **Use top_n wisely**: Analyze 5-10 critical issues, not all groups
3. **Ollama for cost**: Local, free, no API keys needed
4. **OpenAI for quality**: Better analysis for critical production issues
5. **Retry logic**: Network issues happen, retries are essential
6. **Context is king**: Rich context = better analysis

## Troubleshooting

### Ollama Not Available

```bash
# Check if Ollama is running
curl http://localhost:11434/api/tags

# Start Ollama service
ollama serve

# Verify model is pulled
ollama list
```

### Provider Fallback

```python
# Check which providers are available
from llm_providers import LLMProviderFactory

available = LLMProviderFactory.detect_available_providers()
print(f"Available providers: {available}")
```

### Generation Failures

- Check retry count: increase `max_retries`
- Verify model availability: `ollama list`
- Check context size: reduce `max_log_samples`
- Enable debug logging: `logging.basicConfig(level=logging.DEBUG)`

## Future Enhancements

- [ ] Anthropic provider implementation
- [ ] Streaming support for real-time analysis
- [ ] Batch processing optimization
- [ ] Custom prompt templates
- [ ] Multi-language support
- [ ] Integration with monitoring tools

## License

MIT License

## Authors

- Initial implementation: Claude Sonnet 4.5
- Provider abstraction design: Based on user requirements
- Outlines integration: Following Outlines 1.2 API

## References

- [Outlines Library](https://github.com/outlines-dev/outlines)
- [Pydantic](https://docs.pydantic.dev/)
- [Ollama](https://ollama.ai/)
- Heuristic Analysis v6: See `log_parser_v6_main.py`
