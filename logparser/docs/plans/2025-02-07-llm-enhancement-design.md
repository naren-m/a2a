# Log Parser v6 - LLM Enhancement Design

**Date:** 2025-02-07
**Status:** Design Complete - Ready for Implementation
**Author:** Enhanced from Outlines structured generation research

---

## Executive Summary

This design adds optional LLM-powered enhancement to log_parser_v6, providing deeper insights through structured analysis while preserving the fast statistical foundation. Using Outlines for guaranteed schema compliance, the system generates root cause hypotheses, natural language summaries, and correlation reasoning.

**Key Innovation:** Post-processing architecture keeps statistical analysis fast and standalone, with opt-in LLM enhancement when deeper insights are needed.

**Core Capabilities:**
- **Root cause hypotheses** - Ranked likely causes with evidence-based reasoning
- **Natural language summaries** - Human-readable explanations of failures and impact
- **Correlation reasoning** - Explains why services fail together and how cascades propagate
- **Structured output** - Outlines guarantees valid JSON schema compliance
- **Flexible LLM support** - Local Ollama (free) or cloud APIs (OpenAI/Anthropic)

**Design Philosophy:**
- Statistical analysis remains primary workflow (fast, deterministic, no dependencies)
- LLM enhancement is additive and optional (post-processing mode)
- Structured schemas via Outlines (no hallucinated fields)
- Correlation chain batching (efficient LLM usage)
- Graceful degradation (works without LLM)

---

## Architecture Overview

### Two-Stage Analysis Pipeline

**Stage 1: Statistical Analysis (Primary - Always Runs)**

```bash
python log_parser_v6.py /path/to/debug
→ Outputs: log_analysis_v6.json
```

- Parse logs with proven v5 logic
- Apply confidence scoring (repetition, signature, code specificity, service impact)
- Assess impact (duration, density, criticality, blocked operations, cascade risk)
- Detect predictive patterns (acceleration, cascades, resource exhaustion)
- Compare against baseline (normal, elevated, high, anomalous)
- Discover statistical correlations (temporal relationships)
- **Result:** Fast, deterministic analysis with scores and predictions

**Stage 2: LLM Enhancement (Optional - On-Demand)**

```bash
python log_parser_v6.py --llm-enhance log_analysis_v6.json
→ Outputs: log_analysis_v6_enhanced.json
```

- Load statistical analysis results
- Group failure groups by correlation chains
- Send each chain to LLM with full context
- LLM generates structured analysis via Outlines:
  - Ranked root cause hypotheses (1-3 per failure group)
  - Natural language summaries
  - Correlation reasoning (why services are related)
- Merge LLM insights back into analysis JSON
- **Result:** Enhanced analysis with human-readable explanations and hypotheses

### LLM Provider Strategy

**Auto-Detection with Fallback Chain:**

1. **Check for local Ollama** (default preference)
   - Free, private, no internet required
   - Moderate quality reasoning
   - Models: llama3.2, deepseek-r1, etc.

2. **Check for OpenAI API key** (fallback #1)
   - High-quality reasoning (GPT-4o)
   - Fast API responses
   - Cost: ~$0.02-0.08 per correlation chain

3. **Check for Anthropic API key** (fallback #2)
   - High-quality reasoning (Claude Sonnet 4.5)
   - Excellent instruction following
   - Cost: ~$0.01-0.04 per correlation chain

4. **Fail gracefully** with helpful error message if none available

**User can override:** `--llm-provider ollama|openai|anthropic`

---

## Component Design

### 1. Pydantic Schema Design (Outlines Integration)

**Schema Hierarchy:**

```python
from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum


class RootCauseHypothesis(BaseModel):
    """Single root cause hypothesis with confidence."""
    rank: int = Field(..., ge=1, le=3, description="Ranking by likelihood (1=most likely)")
    hypothesis: str = Field(..., min_length=10, max_length=200,
                           description="Concise root cause statement")
    likelihood: float = Field(..., ge=0, le=100,
                             description="Confidence in this hypothesis (0-100)")
    reasoning: str = Field(..., min_length=20, max_length=500,
                          description="Evidence and logic supporting this hypothesis")

    class Config:
        json_schema_extra = {
            "example": {
                "rank": 1,
                "hypothesis": "IPv6 routing misconfiguration preventing API server connectivity",
                "likelihood": 85.0,
                "reasoning": "All 1,367 errors show 'no route to host' for IPv6 address [3000::1]:443. No successful connections observed. Error pattern consistent across 78-minute window."
            }
        }


class CorrelationInsight(BaseModel):
    """Explains why services are correlated."""
    correlation_id: str = Field(..., description="Reference to correlation from statistical analysis")
    explanation: str = Field(..., min_length=30, max_length=400,
                           description="Why these services fail together")
    shared_dependency: Optional[str] = Field(None, description="Common dependency causing correlation")
    cascade_mechanism: Optional[str] = Field(None,
                                            description="How failure propagates between services")

    class Config:
        json_schema_extra = {
            "example": {
                "correlation_id": "CORR001",
                "explanation": "Both kubese-admission and cachemgr depend on the Kubernetes API server. When API server becomes unreachable, both services fail simultaneously.",
                "shared_dependency": "kube-apiserver at [3000::1]:443",
                "cascade_mechanism": "Direct dependency - both services require API server for namespace/node lookups"
            }
        }


class FailureGroupLLMAnalysis(BaseModel):
    """LLM analysis for a single failure group."""
    failure_group_id: str = Field(..., description="ID of analyzed failure group")
    summary: str = Field(..., min_length=50, max_length=300,
                        description="Human-readable explanation of what happened and impact")
    root_cause_hypotheses: List[RootCauseHypothesis] = Field(
        ..., min_items=1, max_items=3,
        description="Ranked list of likely root causes"
    )
    llm_confidence: float = Field(..., ge=0, le=100,
                                 description="LLM's overall confidence in this analysis")


class CorrelationChainAnalysis(BaseModel):
    """LLM analysis of a correlation chain (multiple related failure groups)."""
    chain_id: str = Field(..., description="Unique identifier for this correlation chain")
    services_involved: List[str] = Field(..., min_items=1,
                                        description="Services in this correlation chain")
    chain_summary: str = Field(..., min_length=50, max_length=400,
                              description="Overall narrative of the cascade/correlation")
    correlation_insights: List[CorrelationInsight] = Field(
        default_factory=list,
        description="Explanations for correlations in this chain"
    )
    failure_group_analyses: List[FailureGroupLLMAnalysis] = Field(
        ..., min_items=1,
        description="Individual analysis for each failure group in chain"
    )
    cascade_root_cause: Optional[str] = Field(
        None, description="Primary root cause driving entire cascade"
    )


class EnhancedAnalysisReport(BaseModel):
    """Complete LLM-enhanced analysis report."""
    original_analysis_file: str
    enhancement_timestamp: str
    llm_provider: str = Field(..., description="ollama|openai|anthropic")
    llm_model: str = Field(..., description="Model used (e.g., llama3.2, gpt-4o, claude-sonnet-4.5)")
    correlation_chains: List[CorrelationChainAnalysis] = Field(
        ..., description="Analysis organized by correlation chains"
    )
```

**Schema Benefits:**
- Outlines guarantees valid JSON (no hallucinated fields, no schema violations)
- Field constraints enforce quality (min/max lengths prevent empty/rambling responses)
- Type safety ensures consistency across all LLM calls
- Examples guide LLM to produce high-quality outputs

---

### 2. LLM Integration & Prompt Strategy

**Outlines Integration Pattern:**

```python
from outlines import models, generate

# Provider setup with auto-detection
def get_llm_model(provider: str, model_name: Optional[str] = None):
    """Initialize LLM with provider preference."""
    if provider == "ollama":
        model_name = model_name or "llama3.2"
        return models.ollama(model_name)

    elif provider == "openai":
        model_name = model_name or "gpt-4o"
        return models.openai(model_name)

    elif provider == "anthropic":
        model_name = model_name or "claude-sonnet-4.5"
        return models.anthropic(model_name)

# Structured generation with schema enforcement
model = get_llm_model("ollama")
generator = generate.json(model, CorrelationChainAnalysis)

# Generate with guaranteed schema compliance
result = generator(prompt)  # Returns CorrelationChainAnalysis instance
assert isinstance(result, CorrelationChainAnalysis)  # Type-safe
```

**Prompt Template:**

```python
CORRELATION_CHAIN_PROMPT = """You are a log analysis expert specializing in distributed systems and Kubernetes infrastructure.

TASK: Analyze this correlation chain of related service failures and provide structured insights.

# CONTEXT
Time Range: {time_range}
Total Errors: {total_errors}
Services Involved: {service_list}

# STATISTICAL ANALYSIS SUMMARY
{statistical_summary}

# FAILURE GROUPS IN THIS CHAIN

{failure_groups_detail}

# DETECTED CORRELATIONS

{correlation_patterns}

# YOUR ANALYSIS

Provide:
1. Root cause hypotheses for each failure group (ranked by likelihood with reasoning)
2. Natural language summary explaining what happened and the impact
3. Correlation reasoning - WHY these services are related and HOW failures cascade

Focus on:
- What likely caused these failures (network, config, resource exhaustion, etc.)
- Why the timing and patterns suggest correlation vs coincidence
- What the shared dependencies or cascade mechanisms are

Be specific and evidence-based. Reference error patterns, timing, and service relationships from the data provided.
"""
```

**Context Builder:**

```python
def build_correlation_chain_context(
    chain: List[FailureGroup],
    correlations: List[Dict],
    baseline_data: Optional[Dict]
) -> str:
    """Build rich context for LLM analysis."""

    context = []

    # Time range
    all_starts = [fg.time_window_start for fg in chain]
    all_ends = [fg.time_window_end for fg in chain]
    context.append(f"Time Range: {min(all_starts)} to {max(all_ends)}")

    # Statistical summary
    total_errors = sum(fg.occurrences for fg in chain)
    services = [fg.service for fg in chain]
    context.append(f"Total Errors: {total_errors}")
    context.append(f"Services: {', '.join(services)}")

    # Each failure group detail (full statistical context)
    context.append("\n# FAILURE GROUPS:\n")
    for fg in chain:
        context.append(f"""
## {fg.id} - {fg.service}
- Error Pattern: {fg.error_pattern}
- Occurrences: {fg.occurrences}
- Duration: {fg.time_window_end - fg.time_window_start}
- Error Rate: {fg.occurrences / ((fg.time_window_end - fg.time_window_start).total_seconds() / 60):.1f} per minute

Statistical Scores:
- Confidence: {fg.confidence_score}/100
  - Repetition: {fg.confidence_breakdown.repetition_consistency}
  - Signature: {fg.confidence_breakdown.signature_stability}
- Impact: {fg.impact_metrics.impact_score}/100
  - Service Tier: {fg.impact_metrics.service_tier}
  - Blocked Operations: {', '.join(fg.impact_metrics.blocked_operations)}
  - Cascade Risk: {fg.impact_metrics.cascade_risk}
- Anomaly: {fg.anomaly_status.classification} ({fg.anomaly_status.severity})

Sample Errors:
{format_sample_errors(fg.sample_with_context[:3])}

Predictions:
{format_predictions(fg.predictions)}
""")

    # Correlation patterns from statistical analysis
    context.append("\n# CORRELATIONS:\n")
    for corr in correlations:
        context.append(f"""
- {corr['pattern']}: {corr['correlation_strength']:.0%} correlation
  Trigger: {corr['trigger_condition']}
  Effect: {corr['effect']}
  Observed: {corr['evidence']['observed_in_runs']}/{corr['evidence']['total_runs']} runs
""")

    return "\n".join(context)
```

**Token Management:**

| Metric | Estimate |
|--------|----------|
| Average input per chain | 2,000-4,000 tokens |
| Average output per chain | 800-1,200 tokens |
| Total per chain | ~3,000-5,000 tokens |
| Cost (Ollama) | Free |
| Cost (GPT-4o) | ~$0.02-0.08 per chain |
| Cost (Claude Sonnet) | ~$0.01-0.04 per chain |
| Example (21 FGs in 7 chains) | ~$0.10-0.50 total (API), free (Ollama) |

---

### 3. Correlation Chain Batching Logic

**Goal:** Group related failure groups into logical chains for efficient LLM analysis.

**Chain Discovery Algorithm:**

```python
from typing import List, Set, Dict
from collections import defaultdict

class CorrelationChainBuilder:
    """Build correlation chains from statistical analysis."""

    def __init__(self, failure_groups: List[FailureGroup],
                 correlations: List[Dict]):
        self.failure_groups = {fg.id: fg for fg in failure_groups}
        self.correlations = correlations

    def build_chains(self) -> List[List[FailureGroup]]:
        """
        Build correlation chains using graph traversal.

        Algorithm:
        1. Build graph of failure group relationships from correlations
        2. Find connected components (correlation chains)
        3. Add isolated groups as single-item chains
        4. Sort chains by total impact (prioritize important chains)
        """

        # Step 1: Build adjacency graph
        graph = defaultdict(set)
        for corr in self.correlations:
            trigger_id = self._find_fg_id(corr['trigger_service'])
            affected_ids = self._find_fg_ids(corr.get('affected_services', []))

            # Add edges (bidirectional for traversal)
            if trigger_id:
                for affected_id in affected_ids:
                    graph[trigger_id].add(affected_id)
                    graph[affected_id].add(trigger_id)

        # Step 2: Find connected components (correlation chains)
        visited = set()
        chains = []

        for fg_id in self.failure_groups.keys():
            if fg_id not in visited:
                chain = self._find_connected_component(fg_id, graph, visited)
                chains.append(chain)

        # Step 3: Sort chains by importance
        chains.sort(key=self._calculate_chain_priority, reverse=True)

        return chains

    def _find_connected_component(self, start_id: str,
                                  graph: Dict,
                                  visited: Set) -> List[FailureGroup]:
        """DFS to find all connected failure groups."""
        stack = [start_id]
        component = []

        while stack:
            fg_id = stack.pop()
            if fg_id in visited:
                continue

            visited.add(fg_id)
            component.append(self.failure_groups[fg_id])

            for neighbor_id in graph.get(fg_id, []):
                if neighbor_id not in visited:
                    stack.append(neighbor_id)

        # Sort by timestamp for chronological narrative
        component.sort(key=lambda fg: fg.time_window_start)
        return component

    def _calculate_chain_priority(self, chain: List[FailureGroup]) -> float:
        """
        Calculate priority score for chain.

        Priority factors:
        - Total occurrences (volume of errors)
        - Highest impact score in chain
        - Number of anomalous groups
        - Service tier (Tier 1 = highest priority)
        """
        total_occurrences = sum(fg.occurrences for fg in chain)
        max_impact = max((fg.impact_metrics.impact_score for fg in chain), default=0)
        anomalous_count = sum(1 for fg in chain
                             if fg.anomaly_status.classification == "anomalous")
        min_tier = min((fg.impact_metrics.service_tier for fg in chain), default=4)

        priority = (
            total_occurrences * 0.3 +
            max_impact * 10 * 0.3 +
            anomalous_count * 100 * 0.2 +
            (5 - min_tier) * 100 * 0.2
        )

        return priority
```

**Example Chain Discovery:**

Given correlations:
- CORR001: kubese-admission → cachemgr (strength: 0.85)
- CORR002: kubese-admission → apigwmgr → sp-controller (cascade, strength: 0.78)

**Resulting chains:**

```
Chain 1 (Priority: 8500):
  - FG4301: kubese-admission (1,367 errors)
  - FG9580: cachemgr (528 errors)
  - FG0508: apigwmgr (485 errors)
  - FG6775: sp-controller (396 errors)
  - FG3607: sp-controller (396 errors)
  Total: 5 failure groups, 3,172 errors
  → Single LLM call analyzes entire cascade

Chain 2 (Priority: 850):
  - FG8834: bifrost (40 errors)
  Total: 1 failure group, 40 errors
  → Quick analysis of isolated issue

... (additional chains)
```

**Efficiency Gain:** For 21 failure groups with detected cascades, typically 5-7 LLM calls instead of 21.

---

### 4. Output Format & Enhancement Process

**Enhanced Output Structure:**

```json
{
  "metadata": {
    "version": "6.0-enhanced",
    "generated_at": "2025-02-15T14:30:00Z",
    "original_analysis": "log_analysis_v6.json",
    "enhancement_timestamp": "2025-02-15T15:45:00Z",
    "llm_provider": "ollama",
    "llm_model": "llama3.2",
    "processing_time_seconds": 45.2
  },

  "summary": {
    "total_logs": 95762,
    "error_entries": 5195,
    "failure_groups": 21,
    "anomalies_detected": 3,
    "correlations_matched": 2,

    "llm_enhancement": {
      "correlation_chains_analyzed": 7,
      "failure_groups_analyzed": 21,
      "root_causes_identified": 15,
      "high_confidence_hypotheses": 8
    }
  },

  "failure_groups": [
    {
      "id": "FG4301",
      "service": "kubese-admission",
      "error_pattern": "failed_to_get_namespace",
      "occurrences": 1367,
      "confidence_score": 92,
      "impact_metrics": {...},
      "anomaly_status": {...},
      "predictions": {...},

      "llm_analysis": {
        "summary": "The Kubernetes admission controller lost connectivity to the API server at [3000::1]:443, blocking all namespace access and preventing pod deployments for 78 minutes. This caused a cascading failure affecting cache manager and API gateway services.",

        "root_cause_hypotheses": [
          {
            "rank": 1,
            "hypothesis": "IPv6 routing misconfiguration preventing API server connectivity",
            "likelihood": 85.0,
            "reasoning": "All 1,367 errors show identical 'no route to host' for IPv6 address [3000::1]:443. No successful connections observed. Error pattern perfectly consistent across 78-minute window."
          },
          {
            "rank": 2,
            "hypothesis": "API server pod relocated to unreachable node",
            "likelihood": 65.0,
            "reasoning": "Timing suggests sudden connectivity loss rather than gradual degradation. Could indicate API server pod rescheduled to node without proper IPv6 routing."
          },
          {
            "rank": 3,
            "hypothesis": "Network policy blocking IPv6 traffic to API server",
            "likelihood": 45.0,
            "reasoning": "Consistent blocking pattern could indicate network policy change. However, would expect some variation if policy-based."
          }
        ],

        "llm_confidence": 82.0,
        "correlation_chain_id": "CHAIN001"
      }
    }
  ],

  "correlation_chain_analyses": [
    {
      "chain_id": "CHAIN001",
      "services_involved": ["kubese-admission", "cachemgr", "apigwmgr", "sp-controller"],
      "total_errors": 3172,

      "chain_summary": "Primary failure in kubese-admission (IPv6 routing issue) triggered a cascade affecting cache manager, API gateway, and service package controller. All services depend on Kubernetes API server which became unreachable via IPv6.",

      "cascade_root_cause": "IPv6 routing misconfiguration preventing connectivity to kube-apiserver at [3000::1]:443",

      "correlation_insights": [
        {
          "correlation_id": "CORR001",
          "explanation": "Both kubese-admission and cachemgr depend on the Kubernetes API server for their core operations. When API server became unreachable, both services failed simultaneously attempting namespace and node lookups.",
          "shared_dependency": "kube-apiserver at [3000::1]:443",
          "cascade_mechanism": "Direct dependency - both require API server with no fallback"
        }
      ]
    }
  ]
}
```

**File Naming Convention:**
- Original: `log_analysis_v6.json`
- Enhanced: `log_analysis_v6_enhanced.json`
- Preserves original (can re-enhance with different LLM later)

**Backward Compatibility:**
- All original v6 fields preserved
- LLM fields are additive (`llm_analysis`, `correlation_chain_analyses`)
- Tools reading v6 format continue working (ignore new fields)
- Enhanced format is superset of v6

**Enhancement Workflow:**

```python
def enhance_analysis(analysis_file: str, llm_provider: str = "auto") -> str:
    """
    Enhance statistical analysis with LLM insights.

    Steps:
    1. Load original v6 analysis
    2. Detect LLM provider (auto-detect or user-specified)
    3. Build correlation chains
    4. Analyze each chain with LLM (batched)
    5. Merge LLM results into original analysis
    6. Save enhanced output
    7. Return path to enhanced file
    """

    # Step 1: Load original analysis
    with open(analysis_file) as f:
        analysis = json.load(f)

    failure_groups = [FailureGroup.from_dict(fg) for fg in analysis['failure_groups']]
    correlations = analysis.get('correlation_matches', [])

    # Step 2: Detect/configure LLM
    llm_config = detect_llm_provider(llm_provider)
    model = get_llm_model(llm_config['provider'], llm_config.get('model'))
    generator = generate.json(model, CorrelationChainAnalysis)

    # Step 3: Build correlation chains
    chain_builder = CorrelationChainBuilder(failure_groups, correlations)
    chains = chain_builder.build_chains()

    print(f"Found {len(chains)} correlation chains")

    # Step 4: Analyze chains with LLM
    chain_analyses = []
    for i, chain in enumerate(chains, 1):
        print(f"Analyzing chain {i}/{len(chains)} ({len(chain)} failure groups)...")

        prompt = build_correlation_chain_prompt(chain, correlations)
        llm_analysis = generator(prompt)

        chain_analyses.append(llm_analysis)

    # Step 5: Merge LLM results into original analysis
    enhanced = merge_llm_analysis(analysis, chain_analyses)

    # Step 6: Save enhanced output
    enhanced_file = analysis_file.replace('.json', '_enhanced.json')
    with open(enhanced_file, 'w') as f:
        json.dump(enhanced, f, indent=2)

    print(f"\nEnhanced analysis saved to: {enhanced_file}")
    return enhanced_file
```

---

### 5. Error Handling & Fallback Strategies

**LLM Provider Detection & Fallback:**

```python
def detect_llm_provider(preference: str = "auto") -> Dict:
    """
    Detect available LLM provider with fallback chain.

    Fallback order (auto mode):
    1. Local Ollama (if running)
    2. OpenAI (if API key configured)
    3. Anthropic (if API key configured)
    4. Fail with helpful error
    """

    if preference != "auto":
        return verify_provider(preference)

    # Try Ollama first (free, local, private)
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=2)
        if response.status_code == 200:
            models = response.json().get('models', [])
            if models:
                return {
                    'provider': 'ollama',
                    'model': 'llama3.2',
                    'available_models': [m['name'] for m in models]
                }
    except Exception:
        pass

    # Try OpenAI
    if os.getenv('OPENAI_API_KEY'):
        return {'provider': 'openai', 'model': 'gpt-4o'}

    # Try Anthropic
    if os.getenv('ANTHROPIC_API_KEY'):
        return {'provider': 'anthropic', 'model': 'claude-sonnet-4.5'}

    # No provider available
    raise LLMProviderNotFoundError(
        "No LLM provider available. Options:\n"
        "1. Install Ollama: https://ollama.ai\n"
        "2. Set OPENAI_API_KEY environment variable\n"
        "3. Set ANTHROPIC_API_KEY environment variable"
    )
```

**Graceful Degradation:**

```python
def enhance_analysis_with_fallback(analysis_file: str,
                                   llm_provider: str = "auto") -> str:
    """Enhanced analysis with comprehensive error handling."""

    try:
        llm_config = detect_llm_provider(llm_provider)
        print(f"Using {llm_config['provider']} with model {llm_config['model']}")

    except LLMProviderNotFoundError as e:
        print(f"ERROR: {e}")
        print("\nFalling back to statistical analysis only.")
        return analysis_file

    # Analyze chains with partial failure handling
    successful_analyses = []
    failed_chains = []

    for i, chain in enumerate(chains, 1):
        try:
            print(f"Analyzing chain {i}/{len(chains)}... ", end="")

            analysis = analyze_chain_with_retry(
                chain,
                llm_config,
                max_retries=3
            )

            successful_analyses.append(analysis)
            print("✓ Success")

        except Exception as e:
            failed_chains.append((chain, str(e)))
            print(f"✗ Failed: {e}")
            continue

    # Save results (even if partial)
    if successful_analyses:
        enhanced_file = merge_and_save(
            analysis_file,
            successful_analyses,
            partial=len(failed_chains) > 0
        )

        print(f"\n✓ Enhanced {len(successful_analyses)}/{len(chains)} chains")
        if failed_chains:
            print(f"⚠ {len(failed_chains)} chains failed")

        return enhanced_file
    else:
        print("\n✗ All chains failed to analyze")
        return analysis_file
```

**Retry Strategy:**

```python
def analyze_chain_with_retry(chain: List[FailureGroup],
                             llm_config: Dict,
                             max_retries: int = 3) -> CorrelationChainAnalysis:
    """Analyze with exponential backoff retry."""

    for attempt in range(max_retries):
        try:
            model = get_llm_model(llm_config['provider'], llm_config['model'])
            generator = generate.json(model, CorrelationChainAnalysis)

            prompt = build_prompt(chain)
            result = generator(prompt)

            validate_llm_output(result, chain)
            return result

        except OutlinesSchemaError as e:
            if attempt < max_retries - 1:
                print(f"Schema error, retrying... (attempt {attempt + 2})")
                time.sleep(2 ** attempt)
                continue
            else:
                raise

        except RateLimitError as e:
            if attempt < max_retries - 1:
                wait_time = 10 * (2 ** attempt)
                print(f"Rate limited, waiting {wait_time}s...")
                time.sleep(wait_time)
                continue
            else:
                raise

        except Exception as e:
            if attempt < max_retries - 1:
                print(f"Error: {e}, retrying...")
                time.sleep(2 ** attempt)
                continue
            else:
                raise
```

**Edge Cases:**

| Scenario | Handling |
|----------|----------|
| No correlations found | Each failure group = separate chain |
| Very large chain (>10 FGs) | Split into sub-chains to avoid context overflow |
| LLM timeout | Retry with exponential backoff (3 attempts) |
| Invalid JSON from LLM | Outlines prevents this via schema enforcement |
| API rate limit | Wait and retry with longer delays (10s, 20s, 40s) |
| Ollama not responding | Fall back to API providers if configured |
| All providers fail | Return original statistical analysis with warning |
| Partial success | Save enhanced results for successful chains, note failures |

**User Messages:**

```
✓ Using ollama with model llama3.2
Found 7 correlation chains
Analyzing chain 1/7 (5 failure groups)... ✓ Success
Analyzing chain 2/7 (1 failure groups)... ✓ Success
Analyzing chain 3/7 (2 failure groups)... ✗ Failed: Connection timeout
Retrying chain 3... ✓ Success

✓ Enhanced 7/7 chains successfully
Enhanced analysis saved to: log_analysis_v6_enhanced.json

=== Performance Summary ===
Total time: 45.2s
Input tokens: 18,450
Output tokens: 6,230
Total tokens: 24,680
Estimated cost: $0.00 (ollama - free)
```

---

## Implementation Plan

### Phase 1: Core Infrastructure (Week 1)

**Tasks:**
1. Install Outlines library (`pip install outlines`)
2. Define Pydantic schemas (RootCauseHypothesis, CorrelationInsight, etc.)
3. Implement LLM provider detection with fallback chain
4. Create basic Outlines integration (model loading, generator setup)
5. Write unit tests for schema validation

**Deliverable:** Pydantic schemas defined, LLM provider detection working

### Phase 2: Correlation Chain Batching (Week 1-2)

**Tasks:**
1. Implement CorrelationChainBuilder with graph traversal
2. Add priority scoring for chains
3. Create chain discovery from statistical correlations
4. Write tests for chain building logic

**Deliverable:** Correlation chains correctly identified and prioritized

### Phase 3: Prompt Engineering & Context Building (Week 2)

**Tasks:**
1. Design prompt templates for correlation chain analysis
2. Implement context builder (format failure groups, stats, correlations)
3. Test prompts with local Ollama model
4. Iterate on prompt quality based on LLM outputs
5. Add sample error formatting and prediction formatting

**Deliverable:** High-quality prompts producing good LLM analysis

### Phase 4: LLM Analysis Pipeline (Week 2-3)

**Tasks:**
1. Implement main enhancement workflow (`enhance_analysis` function)
2. Add LLM call orchestration (loop through chains)
3. Implement retry logic with exponential backoff
4. Add validation for LLM outputs
5. Write integration tests with mock LLM responses

**Deliverable:** Complete enhancement pipeline working

### Phase 5: Output Merging & CLI (Week 3)

**Tasks:**
1. Implement merge logic (combine LLM analysis with v6 statistical)
2. Create enhanced output format
3. Add CLI arguments (`--llm-enhance`, `--llm-provider`)
4. Implement performance monitoring and cost estimation
5. Write user documentation

**Deliverable:** Complete CLI tool with enhanced output

### Phase 6: Error Handling & Testing (Week 3-4)

**Tasks:**
1. Add comprehensive error handling (provider failures, timeouts, etc.)
2. Implement graceful degradation paths
3. Write end-to-end tests with real Ollama
4. Test with OpenAI/Anthropic APIs
5. Performance testing and optimization

**Deliverable:** Production-ready, robust enhancement tool

---

## Success Metrics

### Functional Metrics

- ✅ LLM generates valid structured JSON (100% schema compliance via Outlines)
- ✅ Root cause hypotheses are evidence-based and ranked correctly
- ✅ Natural language summaries accurately describe failures and impact
- ✅ Correlation reasoning explains relationships between services
- ✅ Works with Ollama, OpenAI, and Anthropic providers
- ✅ Graceful fallback when LLM unavailable

### Performance Metrics

- ✅ Enhancement completes in <60s for typical bundle (21 failure groups)
- ✅ Ollama (local): free, ~1-2min for 7 chains
- ✅ OpenAI API: <$0.50 for typical bundle, ~30-45s for 7 chains
- ✅ Anthropic API: <$0.30 for typical bundle, ~30-45s for 7 chains
- ✅ Correlation chain batching reduces LLM calls by 60-70%

### Quality Metrics

- ✅ LLM hypotheses match expert analysis in 80%+ of cases
- ✅ Correlation explanations provide actionable debugging insights
- ✅ Summaries understandable by non-experts
- ✅ No hallucinated fields or schema violations

---

## Future Enhancements (Post-v1)

### Potential v2 Features

**Multi-Modal Analysis:**
- Include graphs/charts in prompts for LLMs with vision capabilities
- Generate visual correlation diagrams

**Interactive Refinement:**
- User can ask follow-up questions about specific hypotheses
- LLM provides deeper analysis on demand

**Learning from Feedback:**
- Track which hypotheses led to successful fixes
- Use feedback to improve future analysis quality

**Specialized Models:**
- Fine-tuned models for specific log types (K8s, databases, etc.)
- Domain-specific prompt templates

**Remediation Suggestions:**
- Add optional remediation step (separate from root cause analysis)
- Generate step-by-step fix procedures

---

## Appendix A: Outlines Reference

**What is Outlines:**
- Python library for structured LLM generation
- Guarantees outputs match Pydantic schemas
- Works with any LLM (local or API)
- Prevents hallucination of fields not in schema

**Key Capabilities:**
```python
# Define schema
class MySchema(BaseModel):
    field: str

# Generate structured output
generator = generate.json(model, MySchema)
result = generator(prompt)  # Guaranteed MySchema instance
```

**Installation:**
```bash
pip install outlines
```

**Documentation:** https://github.com/dottxt-ai/outlines

---

## Appendix B: Example Usage

**Complete Workflow:**

```bash
# Step 1: Run statistical analysis (v6)
python log_parser_v6.py /path/to/debug
# → Outputs: log_analysis_v6.json (fast, always works)

# Step 2: Enhance with LLM (optional, when needed)
python log_parser_v6.py --llm-enhance log_analysis_v6.json
# → Outputs: log_analysis_v6_enhanced.json (adds LLM insights)

# Step 3: Use enhanced analysis
cat log_analysis_v6_enhanced.json | jq '.correlation_chain_analyses[0].chain_summary'
# → "Primary failure in kubese-admission (IPv6 routing issue) triggered a cascade..."
```

**With Custom Provider:**

```bash
# Force specific LLM provider
python log_parser_v6.py --llm-enhance log_analysis_v6.json --llm-provider openai

# Use specific model
python log_parser_v6.py --llm-enhance log_analysis_v6.json --llm-provider ollama --llm-model deepseek-r1
```

---

**End of Design Document**
