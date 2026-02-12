#!/usr/bin/env python3
"""
Analyze log parser findings and generate detailed report
"""

import json
from collections import defaultdict, Counter
from pathlib import Path


def analyze_findings(report_path):
    """Generate comprehensive findings report"""

    with open(report_path) as f:
        report = json.load(f)

    print("="*100)
    print("DETAILED FINDINGS REPORT - Debug Log Analysis")
    print("="*100)

    # Summary
    summary = report['summary']
    print(f"\nOVERVIEW")
    print(f"  Total logs parsed: {summary['total_logs']:,}")
    print(f"  Time range: {summary['time_range']['start']} to {summary['time_range']['end']}")
    print(f"  Real failures detected: {summary['failures_detected']:,}")
    print(f"  Clustered into: {summary['failure_clusters']} groups")

    # By category
    print(f"\nLOGS BY CATEGORY")
    for cat, count in summary['categories'].items():
        pct = (count / summary['total_logs']) * 100
        print(f"  {cat.capitalize()}: {count:,} ({pct:.1f}%)")

    # Critical failures analysis
    critical = report['critical_failures']
    print(f"\n{'='*100}")
    print(f"CRITICAL FAILURES ({len(critical)} high-severity issues)")
    print("="*100)

    # Group by error type
    by_error_type = defaultdict(list)
    for failure in critical:
        by_error_type[failure['error_type']].append(failure)

    for error_type, failures in by_error_type.items():
        print(f"\n{error_type.upper()}")
        print("-" * 100)

        for f in failures:
            print(f"\n  Issue ID: {f['id']}")
            print(f"  Severity: {f['severity']}/100")
            print(f"  Service: {f['service']} ({f['category']})")
            print(f"  Occurrences: {f['occurrences']}x over {f['time_span']}")
            print(f"  Error Message:")
            print(f"    {f['sample_message']}")

            if f['code_hints']:
                print(f"  Code Locations (for RCA):")
                for hint in f['code_hints']:
                    print(f"    - {hint['file']}:{hint['line']}")
                    if 'context' in hint:
                        print(f"      Context: {hint['context'][:80]}...")
            print()

    # Top failure clusters analysis
    print(f"\n{'='*100}")
    print(f"TOP 20 FAILURE CLUSTERS (All Severities)")
    print("="*100)

    top_clusters = report['top_failure_clusters'][:20]

    # Group unique errors
    unique_errors = {}
    for cluster in top_clusters:
        key = (cluster['error_type'], cluster['service'], cluster['error_pattern'])
        if key not in unique_errors:
            unique_errors[key] = cluster
        else:
            # Aggregate occurrences
            unique_errors[key]['occurrences'] += cluster['occurrences']

    sorted_unique = sorted(unique_errors.values(),
                          key=lambda x: (x['severity'], x['occurrences']),
                          reverse=True)

    for i, cluster in enumerate(sorted_unique[:15], 1):
        print(f"\n{i}. [{cluster['id']}] {cluster['error_type']}")
        print(f"   Service: {cluster['service']} ({cluster['category']})")
        print(f"   Severity: {cluster['severity']}/100 | Occurrences: {cluster['occurrences']}x")
        print(f"   Pattern: {cluster['error_pattern']}")

        if cluster.get('sample_messages'):
            print(f"   Sample: {cluster['sample_messages'][0][:100]}...")

        if cluster.get('code_hints'):
            print(f"   Code: {cluster['code_hints'][0]['file']}:{cluster['code_hints'][0]['line']}")

    # Failures by category breakdown
    print(f"\n{'='*100}")
    print(f"FAILURES BY CATEGORY")
    print("="*100)

    failures_by_cat = report['failures_by_category']

    for category in ['kubernetes', 'infrastructure', 'application']:
        failures = failures_by_cat.get(category, [])
        if not failures:
            continue

        print(f"\n{category.upper()} ({len(failures)} failure types)")
        print("-" * 100)

        # Group by error type
        error_counts = Counter()
        service_counts = Counter()

        for f in failures:
            error_counts[f['error_type']] += f['occurrences']
            service_counts[f['service']] += 1

        print(f"\n  Error Types:")
        for error_type, count in error_counts.most_common(5):
            print(f"    {error_type}: {count}x")

        print(f"\n  Affected Services:")
        for service, count in service_counts.most_common(5):
            print(f"    {service}: {count} failure types")

        # Show top 5 critical issues
        critical_in_cat = sorted([f for f in failures if f['severity'] >= 70],
                                 key=lambda x: x['severity'], reverse=True)[:5]

        if critical_in_cat:
            print(f"\n  Top Critical Issues:")
            for f in critical_in_cat:
                print(f"    [{f['id']}] {f['error_type']} - {f['service']}")
                print(f"      Severity: {f['severity']}/100 | Occurrences: {f['occurrences']}x")

    # Statistics
    print(f"\n{'='*100}")
    print(f"STATISTICS & INSIGHTS")
    print("="*100)

    all_failures = failures_by_cat.get('kubernetes', []) + \
                   failures_by_cat.get('infrastructure', []) + \
                   failures_by_cat.get('application', [])

    # Severity distribution
    severity_dist = Counter()
    for f in all_failures:
        if f['severity'] >= 85:
            severity_dist['Critical (85-100)'] += 1
        elif f['severity'] >= 70:
            severity_dist['High (70-84)'] += 1
        elif f['severity'] >= 50:
            severity_dist['Medium (50-69)'] += 1
        else:
            severity_dist['Low (<50)'] += 1

    print(f"\nSeverity Distribution:")
    for severity, count in sorted(severity_dist.items(), reverse=True):
        pct = (count / len(all_failures)) * 100 if all_failures else 0
        print(f"  {severity}: {count} ({pct:.1f}%)")

    # Most common error types
    all_error_types = Counter()
    for f in all_failures:
        all_error_types[f['error_type']] += 1

    print(f"\nMost Common Error Types:")
    for error_type, count in all_error_types.most_common(10):
        pct = (count / len(all_failures)) * 100 if all_failures else 0
        print(f"  {error_type}: {count} ({pct:.1f}%)")

    # Most affected services
    all_services = Counter()
    for f in all_failures:
        all_services[f['service']] += 1

    print(f"\nMost Affected Services:")
    for service, count in all_services.most_common(10):
        pct = (count / len(all_failures)) * 100 if all_failures else 0
        print(f"  {service}: {count} failure types ({pct:.1f}%)")

    # Key insights
    print(f"\n{'='*100}")
    print(f"KEY INSIGHTS & RECOMMENDATIONS")
    print("="*100)

    print(f"\n1. PRIMARY ISSUE: API Access Failures")
    print(f"   - Kubernetes API server connectivity issues detected")
    print(f"   - 42 occurrences of 'unable to create node controller'")
    print(f"   - RECOMMENDATION: Check K8s API server status and network connectivity")

    print(f"\n2. NODE REGISTRATION PROBLEMS")
    print(f"   - Falcon service unable to register nodes (492+ occurrences)")
    print(f"   - Code location: watcher.go:43")
    print(f"   - RECOMMENDATION: Investigate node watcher service and cluster membership")

    print(f"\n3. CONFIGURATION ACCESS FAILURES")
    print(f"   - Services unable to retrieve configuration (528+ occurrences)")
    print(f"   - Code location: compute.go:167")
    print(f"   - RECOMMENDATION: Verify config service availability and permissions")

    print(f"\n4. NAMESPACE ACCESS ISSUES")
    print(f"   - Admission controller failing to access namespaces (1,367 occurrences)")
    print(f"   - Code location: resource.go:835")
    print(f"   - RECOMMENDATION: Check RBAC permissions and namespace initialization")

    print(f"\n5. KUBERNETES PREVALENCE")
    print(f"   - 87% of failure clusters are K8s-related")
    print(f"   - Suggests infrastructure/orchestration layer issues")
    print(f"   - RECOMMENDATION: Focus RCA on K8s control plane and networking")

    print(f"\n{'='*100}")
    print(f"NEXT STEPS FOR RCA")
    print("="*100)

    print(f"\n1. Use CodeX MCP to analyze these code locations:")
    code_locations = set()
    for cluster in top_clusters:
        for hint in cluster.get('code_hints', []):
            code_locations.add(f"{hint['file']}:{hint['line']}")

    for loc in sorted(code_locations)[:10]:
        print(f"   - {loc}")

    print(f"\n2. Investigate these services:")
    for service, count in all_services.most_common(5):
        print(f"   - {service} ({count} failure types)")

    print(f"\n3. Focus on these error patterns:")
    for error_type, count in all_error_types.most_common(5):
        print(f"   - {error_type} ({count} occurrences)")

    print(f"\n{'='*100}\n")


if __name__ == "__main__":
    report_path = "/Users/nmudivar/Projects/work/debug/data/log_analysis_v2.json"
    analyze_findings(report_path)
