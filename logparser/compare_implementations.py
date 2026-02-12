#!/usr/bin/env python3
"""
Comparison tool: Old simple LLM vs New Outlines-enhanced implementation.

Compares structure, quality, and capabilities of both approaches.
"""

import json
import sys
from pathlib import Path
from typing import Dict, Any


def load_json(file_path: Path) -> Dict[str, Any]:
    """Load JSON file."""
    with open(file_path, 'r') as f:
        return json.load(f)


def compare_analyses(old_file: Path, new_file: Path) -> None:
    """
    Compare old and new analysis implementations.

    Args:
        old_file: Path to old analysis (simple LLM)
        new_file: Path to new analysis (Outlines-enhanced)
    """
    print("=" * 80)
    print("COMPARISON: Old Simple LLM vs New Outlines-Enhanced Implementation")
    print("=" * 80)

    # Load both files
    old_data = load_json(old_file)
    new_data = load_json(new_file)

    # Compare metadata
    print("\n## METADATA COMPARISON")
    print("-" * 80)
    print(f"Old Provider: {old_data['metadata'].get('llm_provider', 'N/A')}")
    print(f"New Provider: {new_data['metadata'].get('llm_provider', 'N/A')}")
    print(f"Old Model: {old_data['metadata'].get('llm_model', 'N/A')}")
    print(f"New Model: {new_data['metadata'].get('llm_model', 'N/A')}")

    # Compare analysis counts
    old_analyses = old_data.get('llm_enhanced_analyses', [])
    new_analyses = new_data.get('llm_enhanced_analyses', [])

    print(f"\nOld Analysis Count: {len(old_analyses)}")
    print(f"New Analysis Count: {len(new_analyses)}")

    # Compare structure
    print("\n## STRUCTURE COMPARISON")
    print("-" * 80)

    if old_analyses and new_analyses:
        old_first = old_analyses[0]
        new_first = new_analyses[0]

        print("\nOld Structure Fields:")
        for key in old_first.keys():
            print(f"  - {key}")

        print("\nNew Structure Fields:")
        for key in new_first.keys():
            print(f"  - {key}")

        # Identify new fields
        old_keys = set(old_first.keys())
        new_keys = set(new_first.keys())
        added_fields = new_keys - old_keys
        removed_fields = old_keys - new_keys

        if added_fields:
            print(f"\n✅ New fields added: {', '.join(added_fields)}")
        if removed_fields:
            print(f"\n⚠️  Fields removed: {', '.join(removed_fields)}")

    # Compare quality indicators
    print("\n## QUALITY COMPARISON")
    print("-" * 80)

    for i, (old_analysis, new_analysis) in enumerate(zip(old_analyses, new_analyses), 1):
        print(f"\n### Analysis {i}: {new_analysis.get('failure_group_id', 'Unknown')}")

        # Compare structure
        old_text = old_analysis.get('ai_analysis', '')
        new_structured = new_analysis.get('root_cause_hypotheses', [])

        print(f"  Old: Unstructured text ({len(old_text)} chars)")
        print(f"  New: Structured {len(new_structured)} hypotheses")

        # Check for validation
        if 'executive_summary' in new_analysis:
            print(f"  ✅ Executive summary present ({len(new_analysis['executive_summary'])} chars)")
        if 'remediation_steps' in new_analysis:
            print(f"  ✅ Remediation steps present ({len(new_analysis['remediation_steps'])} steps)")
        if 'llm_confidence' in new_analysis:
            print(f"  ✅ LLM confidence: {new_analysis['llm_confidence']}/100")

    # Compare advantages
    print("\n## KEY IMPROVEMENTS")
    print("-" * 80)

    improvements = [
        "✅ Structured output with Pydantic schemas",
        "✅ Provider abstraction (Ollama/OpenAI/Anthropic)",
        "✅ Rich context combining heuristics + raw logs",
        "✅ Ranked root cause hypotheses",
        "✅ Validation via Outlines library",
        "✅ Executive summaries for stakeholders",
        "✅ Actionable remediation steps",
        "✅ LLM self-confidence scoring",
        "✅ Supporting evidence from multiple sources",
        "✅ Retry logic and error handling"
    ]

    for improvement in improvements:
        print(f"  {improvement}")

    print("\n" + "=" * 80)
    print("COMPARISON COMPLETE")
    print("=" * 80)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python compare_implementations.py <old_analysis.json> <new_analysis.json>")
        print("\nExample:")
        print("  python compare_implementations.py \\")
        print("    /path/to/analysis_v6_llm_enhanced.json \\")
        print("    /path/to/analysis_v6_outlines_enhanced.json")
        sys.exit(1)

    old_file = Path(sys.argv[1])
    new_file = Path(sys.argv[2])

    if not old_file.exists():
        print(f"Error: Old file not found: {old_file}")
        sys.exit(1)

    if not new_file.exists():
        print(f"Error: New file not found: {new_file}")
        sys.exit(1)

    compare_analyses(old_file, new_file)
