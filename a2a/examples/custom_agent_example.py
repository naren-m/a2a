"""
Custom Agent Example - Creating your own specialized agents.

This example demonstrates:
- How to create custom agent types by extending BaseAgent
- Implementing specialized behavior and processing logic
- Custom message handling and communication patterns
- Integration with the A2A system and tracing
"""

import tempfile
import sys
import os
from typing import Dict, Any

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from a2a_system import (
    BaseAgent,
    AgentRegistry,
    MessageType,
    Message,
)
from agent_tracer import TraceClient
from agent_tracer.storage import TraceStorageBackend


# Custom Agent 1: Data Validator
class ValidatorAgent(BaseAgent):
    """
    Custom agent that validates data and ensures quality.
    """

    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Validate data according to rules."""
        with self.trace_client.span(f"Validation by {self.agent_id}", "validation"):
            data = task.get("data", {})
            rules = task.get("rules", [])

            self.trace_client.add_step(
                name="Apply Validation Rules",
                step_type="processing",
                input_data={"data": data, "rules": rules},
                output_data={"rules_applied": len(rules)}
            )

            # Simulate validation
            violations = []
            for rule in rules:
                if rule == "required_fields":
                    if not all(k in data for k in ["id", "type"]):
                        violations.append("Missing required fields")
                elif rule == "data_types":
                    if not isinstance(data.get("id"), (int, str)):
                        violations.append("Invalid ID type")

            is_valid = len(violations) == 0

            result = {
                "status": "valid" if is_valid else "invalid",
                "validator": self.agent_id,
                "violations": violations,
                "data_checked": data
            }

            self.trace_client.add_artifact(
                name="Validation Report",
                artifact_type="validation_report",
                content=result
            )

            return result


# Custom Agent 2: Alert Manager
class AlertAgent(BaseAgent):
    """
    Custom agent that monitors for issues and sends alerts.
    """

    def __init__(self, agent_id: str, role: str, trace_client, registry):
        super().__init__(agent_id, role, trace_client, registry)
        self.alert_threshold = 0.7

    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Monitor metrics and send alerts if needed."""
        with self.trace_client.span(f"Alert Monitoring by {self.agent_id}", "monitoring"):
            metrics = task.get("metrics", {})

            self.trace_client.add_step(
                name="Analyze Metrics",
                step_type="analysis",
                input_data={"metrics": metrics},
                output_data={"threshold": self.alert_threshold}
            )

            # Check for issues
            issues = []
            for metric_name, value in metrics.items():
                if isinstance(value, (int, float)) and value > self.alert_threshold:
                    issues.append(f"{metric_name}: {value}")

            # Send alerts if issues found
            if issues:
                for recipient in task.get("notify", []):
                    alert_msg = self.send_message(
                        recipient=recipient,
                        msg_type=MessageType.STATUS_UPDATE,
                        content={
                            "alert_type": "threshold_exceeded",
                            "issues": issues
                        }
                    )

            result = {
                "status": "alert_sent" if issues else "ok",
                "monitor": self.agent_id,
                "issues_detected": len(issues),
                "alerts_sent": len(issues)
            }

            self.trace_client.add_decision(
                name="Alert Decision",
                reasoning=f"Detected {len(issues)} metric violations. Threshold: {self.alert_threshold}",
                criteria=["metric_value > threshold"],
                final_score=1.0 if issues else 0.0
            )

            return result


def main():
    """Run custom agent demo."""
    print("=" * 70)
    print("  Custom Agent Example")
    print("=" * 70)
    print()
    print("This demo shows how to create your own specialized agents")
    print("by extending the BaseAgent class.")
    print()

    # Setup
    storage_dir = tempfile.mkdtemp(prefix="custom_agents_")
    storage = TraceStorageBackend(None, storage_dir)
    trace_client = TraceClient(storage)
    registry = AgentRegistry()

    # Start trace
    trace_id = trace_client.start_trace(
        trigger_type="custom_agent_demo",
        triggered_by="user",
        metadata={"demo": "custom_agents"}
    )

    # Create custom agents
    print("→ Creating custom agents...")
    validator = ValidatorAgent("validator", "Data Validator", trace_client, registry)
    alert_mgr = AlertAgent("alerts", "Alert Manager", trace_client, registry)

    registry.register(validator)
    registry.register(alert_mgr)

    print("✓ Custom agents created:")
    print("  - ValidatorAgent: Validates data against rules")
    print("  - AlertAgent: Monitors metrics and sends alerts")
    print()

    # Example 1: Data Validation
    print("→ Example 1: Data Validation")
    print()

    data_to_validate = {
        "id": 123,
        "type": "user",
        "name": "Alice"
    }

    validation_result = validator.process({
        "data": data_to_validate,
        "rules": ["required_fields", "data_types"]
    })

    print(f"  Validation Status: {validation_result['status']}")
    print(f"  Violations: {len(validation_result['violations'])}")
    if validation_result['violations']:
        for violation in validation_result['violations']:
            print(f"    - {violation}")
    print()

    # Example 2: Alert Monitoring
    print("→ Example 2: Alert Monitoring")
    print()

    metrics = {
        "error_rate": 0.85,
        "latency": 0.65,
        "cpu_usage": 0.90
    }

    alert_result = alert_mgr.process({
        "metrics": metrics,
        "notify": ["validator"]  # Send alerts to validator
    })

    print(f"  Monitor Status: {alert_result['status']}")
    print(f"  Issues Detected: {alert_result['issues_detected']}")
    print(f"  Alerts Sent: {alert_result['alerts_sent']}")
    print()

    # Check validator's inbox for alerts
    if validator.inbox:
        print("→ Validator received alerts:")
        for msg in validator.inbox:
            print(f"  - From: {msg.sender}")
            print(f"    Type: {msg.msg_type.value}")
            print(f"    Issues: {msg.content.get('issues', [])}")
        print()

    # Show communication stats
    stats = registry.get_stats()
    print("=" * 70)
    print("  Summary")
    print("=" * 70)
    print(f"Custom agents created: {stats['total_agents']}")
    print(f"Messages exchanged: {stats['total_messages']}")
    print()
    print("Agent Activity:")
    for agent_id, agent_stats in stats['agents'].items():
        print(f"  {agent_id}:")
        print(f"    Messages sent: {agent_stats['messages_sent']}")
        print(f"    Messages received: {agent_stats['messages_received']}")
    print()

    # Complete trace
    trace_client.complete_trace(
        status="completed",
        summary={
            "demo": "custom_agents",
            "agents_created": stats['total_agents'],
            "validations_performed": 1,
            "alerts_generated": alert_result['alerts_sent']
        }
    )

    print(f"✓ Trace saved to: {storage_dir}")
    print(f"  Trace ID: {trace_id}")
    print()
    print("=" * 70)
    print("To create your own custom agents:")
    print("  1. Extend BaseAgent class")
    print("  2. Implement process() method with your logic")
    print("  3. Use trace_client for observability")
    print("  4. Send/receive messages with other agents")
    print("=" * 70)
    print()


if __name__ == "__main__":
    main()
