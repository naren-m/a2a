#!/usr/bin/env python3
"""Simple standalone script to export traces to Jaeger.

This script doesn't depend on a2a_traced packages.
"""

import json
import sys
from pathlib import Path
from datetime import datetime


def convert_to_jaeger(trace_data, service_name="a2a-agent"):
    """Convert agent_tracer format to Jaeger format."""
    trace_id = trace_data.get("trace_id", "unknown")

    # Convert hex trace_id to 16-byte format for Jaeger
    trace_id_hex = trace_id.replace("-", "")[:32].ljust(32, "0")

    spans = []
    start_time = datetime.fromisoformat(trace_data.get("started_at", datetime.now().isoformat()))

    # Process all spans
    for span_data in trace_data.get("spans", []):
        span_id = span_data.get("span_id", "0")
        parent_id = span_data.get("parent_id")

        # Convert IDs to Jaeger format (hex)
        span_id_hex = span_id.replace("-", "")[:16].ljust(16, "0")
        parent_id_hex = parent_id.replace("-", "")[:16].ljust(16, "0") if parent_id else None

        # Calculate timestamps (microseconds)
        span_start = datetime.fromisoformat(span_data.get("started_at", start_time.isoformat()))
        span_end = datetime.fromisoformat(span_data.get("ended_at", span_start.isoformat()))

        start_us = int(span_start.timestamp() * 1_000_000)
        duration_us = int((span_end - span_start).total_seconds() * 1_000_000)

        # Build Jaeger span
        jaeger_span = {
            "traceID": trace_id_hex,
            "spanID": span_id_hex,
            "operationName": span_data.get("name", "unknown"),
            "startTime": start_us,
            "duration": duration_us,
            "tags": [
                {"key": "span.type", "type": "string", "value": span_data.get("type", "function")},
                {"key": "status", "type": "string", "value": span_data.get("status", "unknown")},
            ],
            "logs": [],
            "references": []
        }

        # Add parent reference if exists
        if parent_id_hex:
            jaeger_span["references"].append({
                "refType": "CHILD_OF",
                "traceID": trace_id_hex,
                "spanID": parent_id_hex
            })

        # Add metadata as tags
        metadata = span_data.get("metadata", {})
        for key, value in metadata.items():
            if value is not None:
                jaeger_span["tags"].append({
                    "key": f"metadata.{key}",
                    "type": "string",
                    "value": str(value)
                })

        spans.append(jaeger_span)

    # Create Jaeger trace structure
    jaeger_trace = {
        "data": [{
            "traceID": trace_id_hex,
            "spans": spans,
            "processes": {
                "p1": {
                    "serviceName": service_name,
                    "tags": [
                        {"key": "trigger_type", "type": "string", "value": trace_data.get("trigger_type", "unknown")},
                        {"key": "triggered_by", "type": "string", "value": trace_data.get("triggered_by", "unknown")},
                    ]
                }
            }
        }]
    }

    # Assign process to all spans
    for span in spans:
        span["processID"] = "p1"

    return jaeger_trace


def send_to_jaeger(jaeger_data, url="http://localhost:14268/api/traces"):
    """Send Jaeger data to collector."""
    try:
        import requests

        # Jaeger expects model.Batch format
        batch = {
            "batch": jaeger_data["data"][0]
        }

        response = requests.post(
            url,
            json=batch,
            headers={"Content-Type": "application/json"}
        )

        if response.status_code == 202:
            print(f"✓ Trace sent successfully")
            return True
        else:
            print(f"⚠ Failed: HTTP {response.status_code}")
            print(f"  Response: {response.text}")
            return False

    except ImportError:
        print("⚠ requests library not found. Install with: pip install requests")
        return False
    except Exception as e:
        print(f"⚠ Error sending to Jaeger: {e}")
        return False


def main():
    if len(sys.argv) < 2:
        print("Usage: python simple_jaeger_export.py <trace_file.json> [--send]")
        sys.exit(1)

    trace_file = Path(sys.argv[1])
    send = "--send" in sys.argv

    if not trace_file.exists():
        print(f"Error: {trace_file} not found")
        sys.exit(1)

    print(f"Converting trace: {trace_file}")

    # Load trace
    with open(trace_file, 'r') as f:
        trace_data = json.load(f)

    # Convert to Jaeger format
    jaeger_data = convert_to_jaeger(trace_data, service_name="simple-demo")

    # Save Jaeger JSON
    output_file = trace_file.parent / f"{trace_file.stem}.jaeger.json"
    with open(output_file, 'w') as f:
        json.dump(jaeger_data, f, indent=2)

    print(f"✓ Saved: {output_file}")
    print(f"  Trace ID: {jaeger_data['data'][0]['traceID']}")
    print(f"  Spans: {len(jaeger_data['data'][0]['spans'])}")

    # Send to Jaeger if requested
    if send:
        print("\nSending to Jaeger...")
        send_to_jaeger(jaeger_data)

    print("\n" + "="*60)
    print("View in Jaeger UI:")
    print("  1. Open: http://localhost:16686")
    print("  2. Select service: simple-demo")
    print("  3. Click 'Find Traces'")
    print("="*60)


if __name__ == "__main__":
    main()
