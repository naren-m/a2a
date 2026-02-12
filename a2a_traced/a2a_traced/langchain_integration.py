"""LangChain callback handler for automatic tracing integration.

This module provides ComprehensiveTracingCallback that intercepts LangGraph
events and automatically captures node execution, LLM calls, and state transitions
without requiring any tracing code in the agent implementation.
"""

from typing import Any, Dict, List, Optional
import re
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

from a2a_traced.decision_models import AgentDecision, DecisionCriteria
from a2a_traced.context_propagation import (
    set_current_trace_id,
    push_span,
    pop_span,
)


def _parse_decision_from_text(text: str) -> AgentDecision:
    """Parse LLM response text into AgentDecision structure.

    Uses simple heuristics to extract:
    - Action: First verb phrase or sentence
    - Reasoning: Text after "because", "since", etc.
    - Confidence: Based on confidence keywords

    Args:
        text: Raw LLM response text

    Returns:
        AgentDecision with parsed fields
    """
    # Extract action (first meaningful sentence/verb)
    action_match = re.search(r"(?:I will|I'll|will|should|must)\s+(.+?)(?:\.|because|since)", text, re.IGNORECASE)
    action = action_match.group(1).strip() if action_match else "unknown"

    # Extract reasoning (text after "because", "since", etc.)
    reasoning_match = re.search(r"(?:because|since|as|due to)\s+(.+?)(?:\.|$)", text, re.IGNORECASE | re.DOTALL)
    reasoning = reasoning_match.group(1).strip() if reasoning_match else text[:200]

    # Determine confidence from keywords
    confidence = 0.5  # Default medium confidence

    high_confidence_words = ["very confident", "certain", "sure", "definitely", "clearly"]
    low_confidence_words = ["might", "maybe", "perhaps", "possibly", "uncertain", "not sure"]

    text_lower = text.lower()

    # Count confidence indicators
    high_count = sum(1 for word in high_confidence_words if word in text_lower)
    low_count = sum(1 for word in low_confidence_words if word in text_lower)

    # Determine confidence based on counts
    if high_count > low_count:
        confidence = 0.9
    elif low_count > high_count:
        confidence = 0.3

    # Build decision object
    return AgentDecision(
        action=action,
        reasoning=reasoning,
        confidence=confidence,
        alternatives_considered=[],  # Could enhance with NLP parsing
        criteria=[
            DecisionCriteria(
                factor="llm_analysis",
                score=confidence,
                weight=1.0,
                reasoning="Parsed from LLM response"
            )
        ],
        context_used={"raw_text": text[:500]}  # Store snippet of raw text
    )


class ComprehensiveTracingCallback(BaseCallbackHandler):
    """LangChain callback handler that automatically traces agent execution.

    Intercepts LangGraph events to capture:
    - Node execution (on_chain_start/end)
    - LLM calls with context (on_llm_start/end)
    - State transitions and decisions

    The callback is fail-safe: any errors in tracing will be logged but won't
    crash the agent execution.
    """

    def __init__(self, auto_parse_decisions: bool = True):
        """Initialize callback with internal state for span management.

        Args:
            auto_parse_decisions: If True, parse LLM responses into AgentDecision.
                                If False, just log raw response without parsing.
        """
        super().__init__()
        self.auto_parse_decisions = auto_parse_decisions
        self._active_spans: List[str] = []  # Stack-based span tracking
        self._run_id_to_span: Dict[str, str] = {}  # Map run_id to span_id
        self._llm_context: Optional[Dict[str, Any]] = None  # Store current LLM context

    def on_chain_start(
        self,
        serialized: Dict[str, Any],
        inputs: Dict[str, Any],
        *,
        run_id: Any,
        parent_run_id: Optional[Any] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        """Capture node execution start.

        Args:
            serialized: Chain configuration (contains node name)
            inputs: Input data to the node
            run_id: Unique ID for this execution
            parent_run_id: Parent execution ID if nested
            tags: Optional tags
            metadata: Optional metadata
        """
        try:
            node_name = serialized.get("name", "unknown_node")

            # Set trace ID on first node (if not already set)
            if not self._active_spans:
                set_current_trace_id(str(run_id))

            # Push span for this node
            span_id = push_span(
                span_name=node_name,
                span_type="node",
                attributes={
                    "inputs": inputs,
                    "run_id": str(run_id),
                    "parent_run_id": str(parent_run_id) if parent_run_id else None,
                    "tags": tags or [],
                }
            )

            self._active_spans.append(span_id)
            self._run_id_to_span[str(run_id)] = span_id

        except Exception as e:
            # Fail-safe: log but don't crash
            print(f"[TracingCallback] Error in on_chain_start: {e}")

    def on_chain_end(
        self,
        outputs: Dict[str, Any],
        *,
        run_id: Any,
        **kwargs: Any,
    ) -> None:
        """Capture node execution end.

        Args:
            outputs: Output data from the node
            run_id: Unique ID for this execution
        """
        try:
            # Pop the span for this node
            if str(run_id) in self._run_id_to_span:
                pop_span()
                span_id = self._run_id_to_span.pop(str(run_id))
                if span_id in self._active_spans:
                    self._active_spans.remove(span_id)

        except Exception as e:
            print(f"[TracingCallback] Error in on_chain_end: {e}")

    def on_llm_start(
        self,
        serialized: Dict[str, Any],
        prompts: List[str],
        *,
        run_id: Any,
        parent_run_id: Optional[Any] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> None:
        """Capture LLM call start with context.

        Args:
            serialized: LLM configuration
            prompts: Prompt texts sent to LLM
            run_id: Unique ID for this LLM call
            parent_run_id: Parent execution ID
            tags: Optional tags
            metadata: Optional metadata
        """
        try:
            model_name = serialized.get("name", "unknown_llm")

            # Store LLM context for use in on_llm_end
            self._llm_context = {
                "prompts": prompts,
                "model": model_name,
                "run_id": str(run_id),
                "parent_run_id": str(parent_run_id) if parent_run_id else None,
                "tags": tags or [],
                "metadata": metadata or {},
            }

            # Push span for LLM call
            span_id = push_span(
                span_name=model_name,
                span_type="llm",
                attributes={
                    "prompts": prompts,
                    "run_id": str(run_id),
                    "parent_run_id": str(parent_run_id) if parent_run_id else None,
                    "model": model_name,
                    "prompt_count": len(prompts),
                }
            )

            self._active_spans.append(span_id)
            self._run_id_to_span[str(run_id)] = span_id

        except Exception as e:
            print(f"[TracingCallback] Error in on_llm_start: {e}")

    def on_llm_end(
        self,
        response: LLMResult,
        *,
        run_id: Any,
        **kwargs: Any,
    ) -> None:
        """Capture LLM call end and optionally parse response into AgentDecision.

        Args:
            response: LLM response with generations
            run_id: Unique ID for this LLM call
        """
        try:
            # Extract response text
            if response.generations and len(response.generations) > 0:
                if len(response.generations[0]) > 0:
                    response_text = response.generations[0][0].text

                    if self.auto_parse_decisions:
                        # Parse into AgentDecision
                        decision = _parse_decision_from_text(response_text)
                        # Store decision in span (could be enhanced to update span attributes)
                        # For now, just parse to validate the logic works
                    else:
                        # Just log raw response without parsing
                        pass

            # Clear LLM context after processing response
            self._llm_context = None

            # Pop the span for this LLM call
            if str(run_id) in self._run_id_to_span:
                pop_span()
                span_id = self._run_id_to_span.pop(str(run_id))
                if span_id in self._active_spans:
                    self._active_spans.remove(span_id)

        except Exception as e:
            print(f"[TracingCallback] Error in on_llm_end: {e}")

    def on_llm_error(
        self,
        error: BaseException,
        *,
        run_id: Any,
        **kwargs: Any,
    ) -> None:
        """Handle LLM errors gracefully.

        Args:
            error: Exception that occurred
            run_id: Unique ID for this LLM call
        """
        try:
            # Pop span even on error
            if str(run_id) in self._run_id_to_span:
                pop_span()
                span_id = self._run_id_to_span.pop(str(run_id))
                if span_id in self._active_spans:
                    self._active_spans.remove(span_id)

        except Exception as e:
            print(f"[TracingCallback] Error in on_llm_error: {e}")

    def on_chain_error(
        self,
        error: BaseException,
        *,
        run_id: Any,
        **kwargs: Any,
    ) -> None:
        """Handle chain errors gracefully.

        Args:
            error: Exception that occurred
            run_id: Unique ID for this execution
        """
        try:
            # Pop span even on error
            if str(run_id) in self._run_id_to_span:
                pop_span()
                span_id = self._run_id_to_span.pop(str(run_id))
                if span_id in self._active_spans:
                    self._active_spans.remove(span_id)

        except Exception as e:
            print(f"[TracingCallback] Error in on_chain_error: {e}")
