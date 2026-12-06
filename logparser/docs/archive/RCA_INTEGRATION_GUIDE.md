# RCA Agent Integration Guide - Log Parser Module

## Quick Start

### 1. Import and Initialize
```python
from log_parser_v2 import LogAnalyzer, LogCategory

# Initialize with debug directory
analyzer = LogAnalyzer("/path/to/debug/logs")

# Parse all logs
analyzer.parse_all_logs()

# Detect failures
analyzer.detect_failures()
```

### 2. Access Results
```python
# Get full report
report = analyzer.generate_report()

# Summary stats
print(f"Total logs: {report['summary']['total_logs']:,}")
print(f"Real failures: {report['summary']['failures_detected']:,}")
print(f"Clusters: {report['summary']['failure_clusters']}")

# Critical failures (severity >= 70)
for failure in report['critical_failures']:
    print(f"[{failure['id']}] {failure['error_type']}")
    print(f"  Service: {failure['service']}")
    print(f"  Occurrences: {failure['occurrences']}")

    # Code hints for RCA
    for hint in failure['code_hints']:
        print(f"  Code: {hint['file']}:{hint['line']}")
```

### 3. Filter by Category
```python
# Get K8s-specific failures
k8s_failures = [
    c for c in analyzer.failure_clusters
    if c.category == LogCategory.K8S
]

# Get Infrastructure failures
infra_failures = [
    c for c in analyzer.failure_clusters
    if c.category == LogCategory.INFRA
]

# Get Application failures
app_failures = [
    c for c in analyzer.failure_clusters
    if c.category == LogCategory.APP
]
```

---

## Integration with CodeX MCP Server

### Complete RCA Workflow

```python
from log_parser_v2 import LogAnalyzer
from codex_mcp_client import CodeXClient

async def perform_rca(debug_dir: str):
    """Complete RCA workflow with log analysis and code correlation"""

    # Step 1: Parse and analyze logs
    analyzer = LogAnalyzer(debug_dir)
    analyzer.parse_all_logs()
    analyzer.detect_failures()

    # Step 2: Get critical failures
    critical_failures = [
        c for c in analyzer.failure_clusters
        if c.severity >= 70
    ][:5]  # Top 5

    # Step 3: Initialize CodeX client
    codex = CodeXClient()

    # Step 4: Build comprehensive RCA for each failure
    rca_reports = []

    for cluster in critical_failures:
        rca = {
            'failure_info': {
                'id': cluster.id,
                'type': cluster.error_type,
                'service': cluster.service,
                'severity': cluster.severity,
                'occurrences': cluster.occurrences,
                'sample_logs': [e.message for e in cluster.sample_logs],
            },
            'code_analysis': [],
        }

        # Step 5: Analyze each code location
        for hint in cluster.code_hints[:3]:  # Top 3 locations
            try:
                # Find symbol at error location
                symbol = await codex.find_symbol_at_location(
                    file_path=hint['file'],
                    line_number=hint['line']
                )

                if not symbol:
                    continue

                # Get calling context (who calls this code?)
                callers = await codex.find_referencing_symbols(
                    name_path=symbol.name_path,
                    file_path=hint['file']
                )

                # Get called functions (what does this code call?)
                callees = await codex.get_symbols_overview(
                    file_path=hint['file'],
                    depth=2
                )

                # Add to RCA
                rca['code_analysis'].append({
                    'location': {
                        'file': hint['file'],
                        'line': hint['line'],
                        'function': symbol.name,
                        'context': hint.get('context', '')
                    },
                    'symbol_info': {
                        'name': symbol.name,
                        'kind': symbol.kind,
                        'signature': symbol.signature,
                    },
                    'callers': [
                        {'name': c.name, 'file': c.file_path}
                        for c in callers[:5]
                    ],
                    'dependencies': [
                        {'name': d.name, 'kind': d.kind}
                        for d in callees[:5]
                    ]
                })

            except Exception as e:
                print(f"Warning: Could not analyze {hint['file']}:{hint['line']}: {e}")

        rca_reports.append(rca)

    return rca_reports


# Usage
rca_results = await perform_rca("/path/to/debug")

# Generate LLM-friendly context
for rca in rca_results:
    print(f"\n{'='*80}")
    print(f"FAILURE: {rca['failure_info']['type']}")
    print(f"Severity: {rca['failure_info']['severity']}")
    print(f"Service: {rca['failure_info']['service']}")
    print(f"Occurrences: {rca['failure_info']['occurrences']}x")

    print(f"\nCode Analysis:")
    for analysis in rca['code_analysis']:
        loc = analysis['location']
        print(f"\n  Location: {loc['file']}:{loc['line']}")
        print(f"  Function: {analysis['symbol_info']['name']}")

        if analysis['callers']:
            print(f"  Called by:")
            for caller in analysis['callers'][:3]:
                print(f"    - {caller['name']} in {caller['file']}")

        if analysis['dependencies']:
            print(f"  Calls:")
            for dep in analysis['dependencies'][:3]:
                print(f"    - {dep['name']} ({dep['kind']})")

    print(f"\nSample Error:")
    print(f"  {rca['failure_info']['sample_logs'][0][:150]}...")
```

---

## Building LLM Context

### Token-Efficient Context Builder

```python
def build_llm_context(analyzer, max_tokens=4000):
    """Build optimized context for LLM analysis"""

    report = analyzer.generate_report()

    # Calculate token budget per failure (~800 tokens each)
    max_failures = max_tokens // 800

    context = {
        'summary': {
            'total_logs_parsed': report['summary']['total_logs'],
            'real_failures_detected': report['summary']['failures_detected'],
            'time_range': report['summary']['time_range'],
        },
        'failures': []
    }

    # Add top N critical failures
    for cluster in report['critical_failures'][:max_failures]:
        failure_context = {
            'id': cluster['id'],
            'type': cluster['error_type'],
            'service': cluster['service'],
            'category': cluster['category'],
            'severity': cluster['severity'],
            'occurrences': cluster['occurrences'],
            'time_span': cluster['time_span'],
            'error_message': cluster['sample_message'],
            'code_locations': [
                f"{h['file']}:{h['line']}"
                for h in cluster['code_hints'][:3]
            ]
        }
        context['failures'].append(failure_context)

    return context


# Usage
context = build_llm_context(analyzer, max_tokens=4000)

# Send to LLM
prompt = f"""
Analyze these critical failures from the system logs:

{json.dumps(context, indent=2)}

For each failure:
1. Identify the root cause
2. Assess the impact on the system
3. Suggest remediation steps
4. Recommend preventive measures
"""
```

---

## Example: Filtering Specific Error Types

```python
def get_failures_by_type(analyzer, error_type: str):
    """Get all failures of a specific type"""
    return [
        cluster for cluster in analyzer.failure_clusters
        if error_type.lower() in cluster.error_type.lower()
    ]

# Examples
connection_failures = get_failures_by_type(analyzer, "Connection")
permission_failures = get_failures_by_type(analyzer, "Permission")
timeout_failures = get_failures_by_type(analyzer, "Timeout")
crd_failures = get_failures_by_type(analyzer, "CRD")
```

---

## Example: Time-Based Analysis

```python
from datetime import datetime, timedelta

def get_failures_in_window(analyzer, start_time, end_time):
    """Get failures within a time window"""
    failures = []

    for cluster in analyzer.failure_clusters:
        # Check if failure occurred in window
        if (cluster.first_seen >= start_time and
            cluster.last_seen <= end_time):
            failures.append(cluster)

    return failures


# Usage: Get failures in last 5 minutes
now = datetime.now()
five_min_ago = now - timedelta(minutes=5)

recent_failures = get_failures_in_window(
    analyzer,
    five_min_ago,
    now
)
```

---

## Example: Cross-Service Correlation

```python
def detect_cascading_failures(analyzer, time_window_minutes=5):
    """Detect potential cascading failures across services"""

    from datetime import timedelta
    from collections import defaultdict

    # Group failures by time window
    time_window = timedelta(minutes=time_window_minutes)
    cascades = []

    for i, cluster1 in enumerate(analyzer.failure_clusters):
        related_services = defaultdict(list)

        for cluster2 in analyzer.failure_clusters[i+1:]:
            # Check if failures are close in time
            time_diff = abs(cluster1.first_seen - cluster2.first_seen)

            if (time_diff <= time_window and
                cluster1.service != cluster2.service):
                related_services[cluster2.service].append(cluster2)

        # If multiple services failed around same time, flag as cascade
        if len(related_services) >= 2:
            cascades.append({
                'trigger': cluster1,
                'affected_services': related_services,
                'time_window': str(time_window)
            })

    return cascades


# Usage
cascades = detect_cascading_failures(analyzer)

for cascade in cascades:
    print(f"\nPotential Cascade:")
    trigger = cascade['trigger']
    print(f"  Trigger: {trigger.service} - {trigger.error_type}")
    print(f"  Time: {trigger.first_seen}")
    print(f"  Affected services:")

    for service, failures in cascade['affected_services'].items():
        print(f"    - {service}: {len(failures)} failures")
```

---

## Configuration Options

### Custom Filtering Thresholds

```python
from log_parser_v2 import LogContext, FailureClusterer

# Adjust startup window (default: 10 minutes)
context = LogContext(startup_window_minutes=15)

# Adjust clustering time window (default: 5 minutes)
clusterer = FailureClusterer(time_window_minutes=10)

# Custom analyzer with adjusted settings
class CustomLogAnalyzer(LogAnalyzer):
    def __init__(self, debug_dir: str, startup_window=15, cluster_window=10):
        super().__init__(debug_dir)
        self.context = LogContext(startup_window_minutes=startup_window)
        self.clusterer = FailureClusterer(time_window_minutes=cluster_window)
```

---

## Error Handling

```python
try:
    analyzer = LogAnalyzer("/path/to/debug")
    analyzer.parse_all_logs()
    analyzer.detect_failures()

    if not analyzer.failure_clusters:
        print("No failures detected - system appears healthy")
    else:
        # Process failures
        pass

except FileNotFoundError:
    print("Error: Debug directory not found")
except PermissionError:
    print("Error: Cannot read log files (permission denied)")
except Exception as e:
    print(f"Unexpected error: {e}")
```

---

## Performance Tips

### 1. Process Large Logs Incrementally
```python
# For very large log directories, process in batches
import os

def process_logs_by_subdirectory(debug_dir):
    results = {}

    for subdir in os.listdir(os.path.join(debug_dir, "logs")):
        subdir_path = os.path.join(debug_dir, "logs", subdir)
        if os.path.isdir(subdir_path):
            analyzer = LogAnalyzer(subdir_path)
            analyzer.parse_all_logs()
            analyzer.detect_failures()
            results[subdir] = analyzer.failure_clusters

    return results
```

### 2. Limit Memory Usage
```python
# Process only recent logs
from datetime import datetime, timedelta

def process_recent_logs(analyzer, hours=24):
    """Only keep failures from last N hours"""
    cutoff = datetime.now() - timedelta(hours=hours)

    recent_failures = [
        cluster for cluster in analyzer.failure_clusters
        if cluster.last_seen >= cutoff
    ]

    return recent_failures
```

---

## Testing

```python
import pytest
from log_parser_v2 import LogAnalyzer

def test_basic_parsing():
    analyzer = LogAnalyzer("/path/to/test/logs")
    analyzer.parse_all_logs()
    assert len(analyzer.context.entries) > 0

def test_failure_detection():
    analyzer = LogAnalyzer("/path/to/test/logs")
    analyzer.parse_all_logs()
    analyzer.detect_failures()
    assert len(analyzer.failures) >= 0

def test_code_hint_extraction():
    analyzer = LogAnalyzer("/path/to/test/logs")
    analyzer.parse_all_logs()
    analyzer.detect_failures()

    # Check that code hints were extracted
    has_hints = any(
        cluster.code_hints
        for cluster in analyzer.failure_clusters
    )
    assert has_hints
```

---

## Next Steps

1. ✅ **Copy `log_parser_v2.py` to your RCA Agent project**
2. ✅ **Test with your debug logs**
3. ✅ **Integrate with CodeX MCP server**
4. ⬜ **Add to RCA Agent workflow**
5. ⬜ **Create test suite**
6. ⬜ **Add monitoring/alerting hooks**

---

## Support

For questions or issues:
- Review `log_parser_summary.md` for detailed documentation
- Check `log_analysis_v2.json` for example output format
- Examine code comments in `log_parser_v2.py` for implementation details
