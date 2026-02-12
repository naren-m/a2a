#!/usr/bin/env python3
"""Complete demo of tracing with Jaeger visualization.

This example shows:
1. Creating traced agent operations
2. Nested function calls with LLM simulation
3. Exporting to Jaeger format
4. Viewing traces in Jaeger UI

Prerequisites:
    1. Start Jaeger: docker-compose up -d
    2. Run this script: python examples/jaeger_demo.py
    3. Open Jaeger UI: http://localhost:16686
"""

import time
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from a2a_traced import (
    traced_agent,
    traced_function,
    traced_llm_call,
    traced_tool,
)
from a2a_traced.exporters import JaegerExporter


@traced_tool(name="web_search")
def search_web(query: str) -> dict:
    """Simulated web search tool."""
    time.sleep(0.1)  # Simulate API latency
    return {
        "query": query,
        "results": [
            {"title": "Result 1", "url": "https://example.com/1"},
            {"title": "Result 2", "url": "https://example.com/2"},
        ],
    }


@traced_tool(name="calculator")
def calculate(a: float, b: float, operation: str = "add") -> float:
    """Simulated calculator tool."""
    time.sleep(0.05)  # Simulate processing
    operations = {
        "add": lambda x, y: x + y,
        "subtract": lambda x, y: x - y,
        "multiply": lambda x, y: x * y,
        "divide": lambda x, y: x / y if y != 0 else 0,
    }
    return operations.get(operation, operations["add"])(a, b)


@traced_llm_call(model="gpt-4", provider="openai")
def call_llm(prompt: str, temperature: float = 0.7) -> str:
    """Simulated LLM call."""
    time.sleep(0.2)  # Simulate API latency
    return f"Generated response for: {prompt[:50]}..."


@traced_function(name="analyze_data")
def analyze_data(data: dict) -> dict:
    """Analyze search results."""
    # Call LLM to analyze
    analysis = call_llm(f"Analyze these results: {data}")

    # Use calculator for metrics
    result_count = len(data.get('results', []))
    score = calculate(result_count, 10, "multiply")

    return {
        "analysis": analysis,
        "result_count": result_count,
        "relevance_score": score,
        "timestamp": time.time(),
    }


@traced_agent(name="research_agent")
def research_agent(topic: str) -> dict:
    """A research agent that searches and analyzes information."""
    print(f"🔍 Researching: {topic}")

    # Step 1: Search for information
    search_results = search_web(topic)
    print(f"   Found {len(search_results['results'])} results")

    # Step 2: Analyze results
    analysis = analyze_data(search_results)
    print(f"   Analysis complete")

    # Step 3: Generate summary with LLM
    summary = call_llm(
        f"Summarize research on {topic} based on {analysis}",
        temperature=0.5
    )
    print(f"   Summary generated")

    return {
        "topic": topic,
        "search_results": search_results,
        "analysis": analysis,
        "summary": summary,
    }


def main():
    print("=" * 60)
    print("A2A Traced - Jaeger Integration Demo")
    print("=" * 60)
    print()

    # Run the research agent
    print("Step 1: Running traced agent...")
    result = research_agent("AI agent frameworks")
    print(f"\n✓ Agent execution complete")
    print(f"  Results: {len(result)} keys")
    print()

    # Export to Jaeger
    print("Step 2: Exporting traces to Jaeger format...")
    exporter = JaegerExporter(service_name="research-agent-demo")

    # Export traces directory to jaeger format
    traces_dir = Path("traces")
    jaeger_dir = Path("jaeger_traces")

    if traces_dir.exists():
        exporter.export_directory(str(traces_dir), str(jaeger_dir))
        print(f"✓ Traces exported to {jaeger_dir}/")
    else:
        print("⚠ No traces directory found")
        return

    print()

    # Send to Jaeger collector
    print("Step 3: Sending traces to Jaeger...")
    import json

    trace_files = list(traces_dir.glob("*/trace.json"))
    if trace_files:
        latest_trace = max(trace_files, key=lambda p: p.stat().st_mtime)
        print(f"   Sending: {latest_trace.parent.name}")

        with open(latest_trace, 'r') as f:
            trace_data = json.load(f)

        try:
            exporter.send_to_jaeger(trace_data, "http://localhost:14268/api/traces")
            print("✓ Traces sent to Jaeger successfully!")
        except Exception as e:
            print(f"⚠ Could not send to Jaeger: {e}")
            print("   Make sure Jaeger is running: docker-compose up -d")
    else:
        print("⚠ No trace files found")

    print()
    print("=" * 60)
    print("View traces in Jaeger UI:")
    print("  1. Open: http://localhost:16686")
    print("  2. Select service: research-agent-demo")
    print("  3. Click 'Find Traces'")
    print("=" * 60)


if __name__ == "__main__":
    main()
