"""Test decision model structures."""

import pytest
from pydantic import ValidationError


def test_decision_criteria_validation():
    """Test DecisionCriteria validates scores."""
    from a2a_traced.decision_models import DecisionCriteria

    # Should fail - score out of range
    with pytest.raises(ValidationError):
        DecisionCriteria(factor="test", score=1.5)


def test_agent_decision_structure():
    """Test AgentDecision has required fields."""
    from a2a_traced.decision_models import AgentDecision

    decision = AgentDecision(
        action="test_action",
        reasoning="test reasoning",
        confidence=0.85,
        alternatives_considered=["alt1"],
        criteria=[],
        context_used={}
    )

    assert decision.action == "test_action"
    assert decision.confidence == 0.85


def test_llm_context_structure():
    """Test LLMContext captures required fields."""
    from a2a_traced.decision_models import LLMContext

    context = LLMContext(
        model="gpt-4",
        temperature=0.7,
        messages=[{"role": "user", "content": "test"}],
        prompt_tokens=10,
        tools_available=[],
        agent_state={}
    )

    assert context.model == "gpt-4"
    assert len(context.messages) == 1
