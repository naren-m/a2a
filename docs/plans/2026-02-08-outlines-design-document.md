# Outlines-Enhanced LLM Log Analysis: Design Document

**Date:** 2026-02-08
**Status:** ✅ Implemented and Tested
**Implementation:** See `README_OUTLINES.md` for usage

---

## Executive Summary

This document captures the design decisions for enhancing the log analysis system with structured LLM output using the Outlines library. The implementation provides provider abstraction (Ollama/OpenAI/Anthropic), rich context building, and validated structured output.

**Key Achievement:** Merged two approaches—letting LLMs feed on both heuristic metrics AND raw logs—while maintaining provider flexibility through abstraction.

---

## Design Goals

### Primary Goals
1. **Structured Output**: Use Outlines + Pydantic for validated, machine-readable LLM output
2. **Provider Abstraction**: Generic AI layer supporting Ollama (now) + OpenAI/Anthropic (future)
3. **Rich Context**: Feed LLMs both heuristic analysis AND raw log samples
4. **Two-Stage Pipeline**: Heuristics first (fast screening) → LLM enhancement (deep analysis)

### Non-Goals
- Real-time streaming analysis
- Custom prompt template DSL
- Multi-language LLM support
- Integration with specific monitoring tools

---

## Architecture

### System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                   INPUT: Heuristic Analysis (v6)            │
│  • 95K log entries → 21 failure groups                      │
│  • Confidence scores, impact metrics, anomaly detection     │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              LAYER 1: Rich Context Builder                  │
│  Purpose: Combine quantitative + qualitative evidence       │
│  Input:  Heuristics + raw logs + baseline                   │
│  Output: Structured markdown prompt (6 sections)            │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              LAYER 2: Provider Abstraction                  │
│  Purpose: Unified interface for multiple LLM backends       │
│  Providers: Ollama (local) → OpenAI → Anthropic             │
│  Fallback: Auto-detection with priority chain               │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              LAYER 3: Outlines Generation                   │
│  Purpose: Constrained generation with schema validation     │
│  Input:  Prompt + Pydantic schema                           │
│  Output: Validated FailureGroupAnalysis instance            │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              OUTPUT: Enhanced Analysis JSON                 │
│  • Ranked root cause hypotheses (1-3)                       │
│  • Executive summaries + remediation steps                  │
│  • Supporting evidence + confidence scores                  │
└─────────────────────────────────────────────────────────────┘
```

### Component Breakdown

#### 1. Pydantic Schemas (`llm_schemas.py`)

**Purpose:** Define validated structure for LLM output

**Key Schemas:**
```python
RootCauseHypothesis
  ├─ rank: int (1-3)
  ├─ hypothesis: str (20-200 chars)
  ├─ likelihood: float (0-100)
  ├─ reasoning: str (50-500 chars)
  └─ supporting_evidence: List[str] (max 5)

FailureGroupAnalysis
  ├─ failure_group_id: str
  ├─ service: str
  ├─ error_pattern: str
  ├─ executive_summary: str (100-400 chars)
  ├─ root_cause_hypotheses: List[RootCauseHypothesis] (1-3)
  ├─ heuristic_validation: dict
  ├─ raw_log_evidence: List[str] (1-5)
  ├─ remediation_steps: List[str] (1-5)
  └─ llm_confidence: float (0-100)

EnhancedAnalysisReport
  ├─ metadata: dict
  ├─ summary: dict
  └─ analyses: List[FailureGroupAnalysis] (min 1)
```

**Design Decisions:**
- **String length constraints**: Force LLMs to be concise yet informative
- **Ranked hypotheses**: Multiple alternatives with likelihood scores
- **Min/max item counts**: Prevent empty results and excessive verbosity
- **Self-confidence**: LLM evaluates its own analysis quality

#### 2. Provider Abstraction (`llm_providers.py`)

**Purpose:** Unified interface supporting multiple LLM backends

**Abstract Base Class:**
```python
class LLMProvider(ABC):
    @abstractmethod
    def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> BaseModel
    @abstractmethod
    def is_available(self) -> bool
    @abstractmethod
    def get_model_info(self) -> Dict[str, Any]
```

**Concrete Implementations:**

1. **OllamaProvider**
   - Uses Outlines 1.2 API: `Ollama(client, model_name)`
   - Requires ollama Python package + running Ollama service
   - Returns JSON string → parsed into Pydantic model
   - Default model: `llama3.1:8b`

2. **OpenAIProvider**
   - Uses Outlines 1.2 API: `OpenAI(client, model_name)`
   - Requires openai package + OPENAI_API_KEY
   - Graceful import handling with OPENAI_AVAILABLE flag
   - Default model: `gpt-4`

3. **AnthropicProvider**
   - Placeholder implementation (NotImplementedError)
   - Future: Claude models via Anthropic API
   - Design ready, awaiting Outlines support

**Factory Pattern:**
```python
LLMProviderFactory
  ├─ detect_available_providers() → List[str]
  ├─ get_provider(name=None, model=None) → LLMProvider
  └─ Fallback chain: Ollama → OpenAI → Anthropic
```

**Design Decisions:**
- **Auto-detection**: Check availability at runtime, pick best option
- **Explicit override**: Users can force specific provider
- **Graceful degradation**: Continue if one provider unavailable
- **Lazy initialization**: Only create client/model when needed

#### 3. Rich Context Builder (`context_builder.py`)

**Purpose:** Combine quantitative heuristics with qualitative log evidence

**Context Sections:**

1. **Failure Group Overview**
   - Service name, error pattern, occurrences
   - Time window and duration

2. **Heuristic Metrics**
   - Confidence score (0-100) with breakdown
   - 4-factor weighted: repetition, signature, specificity, impact

3. **Impact Analysis**
   - Impact score (0-100)
   - Error rate per minute
   - Service tier (1=critical, 4=low)
   - Blocked operations
   - Cascade risk

4. **Anomaly Status**
   - Classification (normal/anomalous)
   - Severity level
   - Baseline comparison (current vs median/P75/max)

5. **Correlations**
   - Related patterns
   - Correlation strength
   - Temporal offsets

6. **Raw Log Evidence**
   - Sample log entries (configurable, default 5)
   - Timestamps, levels, messages
   - Truncation indicator if more logs exist

**Design Decisions:**
- **Markdown formatting**: Clear sections for LLM parsing
- **Configurable samples**: Balance context richness vs token cost
- **Graceful degradation**: Handle missing fields without errors
- **Prompt instructions**: Embedded in `build_analysis_prompt()`

#### 4. Outlines Enhancer (`outlines_enhancer.py`)

**Purpose:** Main orchestrator coordinating all components

**Key Responsibilities:**

1. **Provider Management**
   - Initialize via LLMProviderFactory
   - Cache provider instance
   - Log provider info

2. **Batch Processing**
   - Load heuristic analysis JSON
   - Filter to top_n failure groups
   - Process each group sequentially

3. **Retry Logic**
   - Configurable max_retries (default 3)
   - Log each attempt
   - Continue with other groups on persistent failure

4. **Output Generation**
   - Build metadata (provider, model, timestamp)
   - Aggregate summary statistics
   - Convert Pydantic models to JSON-serializable dicts

**API Design:**
```python
OutlinesLLMEnhancer(
    provider_name=None,      # Auto-detect if None
    model=None,              # Provider default if None
    top_n=5,                 # Analyze top 5 groups
    max_retries=3,           # Retry failed calls
    max_log_samples=5        # Logs per context
)

.analyze_failure_group(fg, logs, baseline) → FailureGroupAnalysis
.enhance_analysis_file(input, output, logs) → Path
```

**Design Decisions:**
- **Top-N filtering**: Focus resources on critical issues
- **Sequential processing**: Simpler error handling than parallel
- **Retry with logging**: Network issues are common, retries essential
- **Continue on failure**: One bad group shouldn't block others

---

## Design Decisions

### Decision 1: Two-Stage Pipeline (Not Unified)

**Options Considered:**
- A) Unified analysis (single pass)
- B) Two-stage pipeline (heuristics → LLM)
- C) LLM-only (no heuristics)

**Chosen:** B - Two-stage pipeline

**Rationale:**
- **Efficiency**: Heuristics filter 95K entries → 21 groups in 30 seconds
- **Cost**: LLM only analyzes top 5 (76% reduction)
- **Offline capability**: Heuristics work without LLM
- **Best of both**: Quantitative validation + qualitative insight

**Trade-offs:**
- ✅ Fast and cost-effective
- ✅ Works without LLM access
- ⚠️ Two-step process (more complex)
- ⚠️ LLM doesn't see all logs directly

### Decision 2: Provider Abstraction (Generic AI Layer)

**User Requirement:** "I want a generic AI layer. now it is ollama, later i can use something else."

**Implementation:**
- Abstract base class: `LLMProvider`
- Factory pattern with auto-detection
- Fallback chain: Ollama → OpenAI → Anthropic

**Rationale:**
- **Future-proof**: Easy to add new providers
- **Flexibility**: Users choose provider + model
- **Portability**: Same code works with any provider

**Trade-offs:**
- ✅ Provider-agnostic
- ✅ Easy to extend
- ⚠️ More abstraction layers
- ⚠️ API differences need handling

### Decision 3: Outlines Library (Structured Output)

**Options Considered:**
- A) JSON mode with manual parsing
- B) Outlines with Pydantic schemas
- C) Grammar-based generation

**Chosen:** B - Outlines with Pydantic

**Rationale:**
- **Validation**: Pydantic enforces constraints at LLM generation time
- **Type safety**: Structured objects, not strings
- **Error prevention**: Invalid outputs rejected by Outlines
- **Developer experience**: Natural Python workflow

**Trade-offs:**
- ✅ Guaranteed valid output
- ✅ Type-safe, testable
- ⚠️ Learning curve for Outlines API
- ⚠️ Not all providers supported equally

### Decision 4: Rich Context (Heuristics + Logs)

**Options Considered:**
- A) Heuristics only (quantitative)
- B) Raw logs only (qualitative)
- C) Both (hybrid)

**Chosen:** C - Both (hybrid)

**Rationale:**
- **Quantitative**: Heuristics provide statistical confidence
- **Qualitative**: Raw logs show actual error messages
- **Synergy**: Numbers + context = better root cause analysis
- **Evidence**: Multiple sources validate hypotheses

**Trade-offs:**
- ✅ Comprehensive context
- ✅ Better LLM analysis
- ⚠️ Higher token usage
- ⚠️ More complex context building

### Decision 5: Retry Logic (3 Retries Default)

**Rationale:**
- Network issues are common with LLM APIs
- Transient failures shouldn't block entire analysis
- 3 retries balances reliability vs latency

**Trade-offs:**
- ✅ Robust to network issues
- ✅ Better success rate
- ⚠️ Increased latency on failures
- ⚠️ Higher API costs (if retries succeed)

---

## Implementation Notes

### Testing Strategy

**40 new tests across 4 test suites:**

1. **Schemas** (7 tests): Pydantic validation, field constraints
2. **Providers** (16 tests): Provider availability, generation, factory
3. **Context Builder** (9 tests): Context sections, formatting, edge cases
4. **Enhancer** (8 tests): Initialization, retry logic, batch processing

**Test Philosophy:**
- TDD approach: Test → Fail → Implement → Pass → Commit
- Mock external dependencies (LLM calls, file I/O)
- Test both happy path and error conditions
- Verify Pydantic validation works as expected

### Performance Considerations

**Benchmarks:**
- Heuristic analysis: ~30 seconds for 95K logs
- LLM enhancement: ~2-3 minutes for top 5 groups
- Total pipeline: ~3 minutes end-to-end

**Token Usage:**
- Context: ~1-2K tokens per failure group
- Output: ~1-2K tokens per analysis
- Total: ~2-4K tokens per group

**Cost Estimates:**
- Ollama: Free (local)
- OpenAI GPT-4: ~$0.01-0.05 per group
- For 5 groups: ~$0.05-0.25 total

### Error Handling

**Provider Unavailability:**
- Auto-detect and fall back to next provider
- Raise error if no providers available
- Log provider selection

**Generation Failures:**
- Retry with exponential backoff (not implemented yet)
- Log each retry attempt
- Continue with other groups on persistent failure

**Invalid Output:**
- Pydantic validation catches schema violations
- Outlines prevents most invalid outputs
- Retry on validation errors

---

## Future Enhancements

### Short-term
- [ ] Implement Anthropic provider (pending Outlines support)
- [ ] Add exponential backoff to retry logic
- [ ] Support streaming generation for real-time feedback
- [ ] Custom prompt templates via config files

### Medium-term
- [ ] Parallel processing of failure groups
- [ ] Caching layer for expensive LLM calls
- [ ] A/B testing framework for prompt variations
- [ ] Integration with log management tools (Splunk, ELK)

### Long-term
- [ ] Multi-model ensemble (combine multiple LLM opinions)
- [ ] Active learning (improve prompts based on feedback)
- [ ] Auto-remediation (execute remediation steps automatically)
- [ ] Real-time streaming analysis pipeline

---

## Lessons Learned

### What Went Well

1. **Provider abstraction**: Easy to switch between Ollama and OpenAI
2. **TDD approach**: Caught many edge cases early
3. **Pydantic + Outlines**: Structured output "just worked"
4. **Rich context**: LLMs gave better analysis with both heuristics and logs

### Challenges Overcome

1. **Outlines API changes**: API evolved from 0.x to 1.2, required adaptation
2. **Mock complexity**: Testing with mocked LLM responses was tricky
3. **String length validation**: Finding right balance for field constraints
4. **Provider detection**: Handling missing dependencies gracefully

### What Would We Do Differently

1. **Streaming sooner**: Batch processing works but streaming would be better UX
2. **Parallel processing**: Sequential is simple but slower than needed
3. **More aggressive caching**: Could reduce LLM calls significantly
4. **Custom prompt DSL**: Hardcoded prompts are limiting

---

## Conclusion

The Outlines-enhanced implementation successfully achieves all primary goals:

✅ **Structured Output**: Pydantic + Outlines ensure valid, machine-readable results
✅ **Provider Abstraction**: Generic AI layer supporting multiple backends
✅ **Rich Context**: LLMs analyze both quantitative metrics and qualitative logs
✅ **Two-Stage Pipeline**: Fast heuristic screening + deep LLM analysis

**Key Metrics:**
- 40 new tests, all passing
- 4 core components, fully documented
- 3 LLM providers supported (2 working, 1 placeholder)
- 76% efficiency gain (analyze top 5 of 21 groups)

**Production Readiness:**
- ✅ Comprehensive test coverage
- ✅ Error handling and retry logic
- ✅ Provider fallback and auto-detection
- ✅ Complete documentation
- ⚠️ Manual scaling (no parallelization yet)
- ⚠️ No production monitoring integration

---

**Document Status:** Complete
**Implementation Status:** ✅ Fully Implemented
**Testing Status:** ✅ 40/40 Tests Passing
**Documentation Status:** ✅ README + Design Doc Complete

**Next Steps:** Deploy to production environment for real-world validation.
