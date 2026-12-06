#!/usr/bin/env python3
"""
Log Parser MVP - Parses debug logs, filters noise, detects real failures, and clusters them.
Handles K8s, Infrastructure, and Application logs with code hint extraction for RCA.
"""

import re
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum


# ---------------------------------------------------------------------------
# Data Model
# ---------------------------------------------------------------------------

class LogCategory(Enum):
    K8S = "kubernetes"
    INFRA = "infrastructure"
    APP = "application"


@dataclass
class LogEntry:
    timestamp: Optional[datetime]
    level: str
    message: str
    service: str
    file_path: str
    category: LogCategory
    raw_line: str
    metadata: Dict = field(default_factory=dict)
    source_file: Optional[str] = None
    source_line: Optional[int] = None


@dataclass
class FailureCluster:
    id: str
    severity: int
    service: str
    error_type: str
    first_seen: datetime
    last_seen: datetime
    occurrences: int
    sample_logs: List[LogEntry]
    error_pattern: str
    category: LogCategory
    code_hints: List[Dict] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Shared Constants
# ---------------------------------------------------------------------------

# Each tuple: (substring_test, signature_key, human_label)
# substring_test is a callable (str -> bool) applied to the lowercased message.
ERROR_PATTERNS: List[tuple] = [
    (lambda m: 'connection refused' in m,   'connection_refused',   'Connection Refused'),
    (lambda m: 'failed to create crd' in m, 'crd_creation_failed',  'CRD Creation Failed'),
    (lambda m: 'failed to get api' in m,    'api_access_failed',    'API Access Failed'),
    (lambda m: 'timeout' in m,              'timeout',              'Timeout'),
    (lambda m: 'permission denied' in m or 'forbidden' in m,
                                            'permission_denied',    'Permission Denied'),
    (lambda m: 'not found' in m or '404' in m,
                                            'not_found',            'Resource Not Found'),
    (lambda m: 'panic' in m,                'panic',                'Panic'),
]

TIMESTAMP_FORMATS = [
    '%Y/%m/%d %H:%M:%S',
    '%Y-%m-%dT%H:%M:%SZ',
]

LEVEL_PATTERNS = [
    (re.compile(r'\bFATAL\b', re.IGNORECASE),          'FATAL'),
    (re.compile(r'\bPANIC\b', re.IGNORECASE),          'PANIC'),
    (re.compile(r'\[ERR\]|\bERROR\b', re.IGNORECASE),  'ERROR'),
    (re.compile(r'\bWARN\b', re.IGNORECASE),            'WARN'),
    (re.compile(r'\bINFO\b', re.IGNORECASE),            'INFO'),
    (re.compile(r'\bDEBUG\b', re.IGNORECASE),           'DEBUG'),
]

# Pre-compiled regexes for noise filtering
NOISE_PATTERNS = [
    re.compile(r'^--\w+'),                      # Command-line flags/help text
    re.compile(r'^\s+--'),                       # Indented help text
    re.compile(r'Usage:'),                       # Usage documentation
    re.compile(r'^\s+\w+\s+\w+\s+\w+.*\s+#'),  # Configuration comments
    re.compile(r'^\[?\d+\]?\s*$'),               # Just numbers
    re.compile(r'^=+$'),                         # Separator lines
    re.compile(r'^-+$'),                         # Separator lines
]

BENIGN_KEYWORDS = frozenset([
    'successfully', 'completed', 'started', 'initialized',
    'ready', 'healthy', 'created', 'loaded',
])

FATAL_INDICATORS = frozenset(['failed', 'error:', 'exception', 'unable to'])

ERROR_INDICATORS = [
    'failed to', 'unable to', 'error:', 'exception:',
    'could not', 'cannot', 'timeout', 'denied',
]

STANDARD_LOG_RE = re.compile(
    r'^(\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})\s+\[(\w+)\]\s+(.+)$'
)

CODE_HINT_RE = re.compile(r'([a-zA-Z0-9_/.-]+\.go):(\d+)')

RETRY_RE = re.compile(r'retrying in \d+s \(\d+ left\)')

SIGNATURE_REPLACEMENTS = [
    (re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[.\d]*Z?'), '<TS>'),
    (re.compile(r'\d+\.\d+\.\d+\.\d+'),                           '<IP>'),
    (re.compile(r':\d+'),                                          ':<PORT>'),
    (re.compile(r'[0-9a-f]{8,}'),                                  '<ID>'),
]


# ---------------------------------------------------------------------------
# Categorization
# ---------------------------------------------------------------------------

K8S_MARKERS = ('/k8/', 'kube-', 'pods/', 'csi-')
INFRA_MARKERS = ('/k8_infra/', 'apigw', 'spm', 'redis', 'tyk', 'srms')


def categorize_log_path(file_path: str) -> LogCategory:
    """Categorize a log file into K8s, Infrastructure, or Application."""
    path = file_path.lower()
    if any(marker in path for marker in K8S_MARKERS):
        return LogCategory.K8S
    if any(marker in path for marker in INFRA_MARKERS):
        return LogCategory.INFRA
    return LogCategory.APP


# ---------------------------------------------------------------------------
# Parsing Helpers
# ---------------------------------------------------------------------------

def parse_timestamp(ts_str: str) -> Optional[datetime]:
    """Try known timestamp formats. Strips fractional seconds before matching."""
    clean = ts_str.split('.')[0].rstrip('Z') if '.' in ts_str else ts_str.rstrip('Z')
    for fmt in TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(clean, fmt.rstrip('Z'))
        except ValueError:
            continue
    return None


def extract_level(line: str, json_data: Optional[Dict] = None) -> str:
    """Extract log level from JSON data or by scanning the raw line."""
    if json_data and 'level' in json_data:
        return json_data['level'].upper()

    for pattern, level in LEVEL_PATTERNS:
        if pattern.search(line):
            return level
    return 'INFO'


def extract_code_hints(line: str) -> List[Dict]:
    """Extract unique file:line references from a log line."""
    seen = set()
    hints = []
    for match in CODE_HINT_RE.finditer(line):
        key = (match.group(1), int(match.group(2)))
        if key not in seen:
            seen.add(key)
            hints.append({'file': key[0], 'line': key[1]})
    return hints


def parse_line(line: str, file_path: str, service: str,
               category: LogCategory) -> Optional[LogEntry]:
    """Parse a single log line into a LogEntry."""
    line = line.strip()
    if not line:
        return None

    timestamp = None
    level = 'INFO'
    message = line
    metadata = {}

    if line.startswith('{'):
        try:
            data = json.loads(line)
            timestamp = parse_timestamp(data.get('time', ''))
            level = extract_level(line, data)
            message = data.get('message', line)
            metadata = {k: v for k, v in data.items()
                        if k not in ('time', 'level', 'message')}
        except json.JSONDecodeError:
            pass
    else:
        match = STANDARD_LOG_RE.match(line)
        if match:
            timestamp = parse_timestamp(match.group(1))
            level = match.group(2).upper()
            message = match.group(3)
        else:
            level = extract_level(line)

    code_hints = extract_code_hints(line)
    source_file = code_hints[0]['file'] if code_hints else None
    source_line = code_hints[0]['line'] if code_hints else None

    return LogEntry(
        timestamp=timestamp,
        level=level,
        message=message,
        service=service,
        file_path=file_path,
        category=category,
        raw_line=line,
        metadata=metadata,
        source_file=source_file,
        source_line=source_line,
    )


# ---------------------------------------------------------------------------
# Error Pattern Matching
# ---------------------------------------------------------------------------

def match_error_pattern(message: str) -> Optional[tuple]:
    """Return (signature_key, human_label) for the first matching error pattern, or None."""
    msg = message.lower()
    for test, sig, label in ERROR_PATTERNS:
        if test(msg):
            return sig, label
    return None


def get_error_signature(entry: LogEntry) -> str:
    """Produce a stable clustering key for an error entry."""
    result = match_error_pattern(entry.message)
    if result:
        return result[0]
    words = re.findall(r'\b\w+\b', entry.message.lower())
    return '_'.join(words[:4]) if words else 'unknown'


def get_error_type(entry: LogEntry) -> str:
    """Produce a human-readable error type label."""
    result = match_error_pattern(entry.message)
    if result:
        return result[1]
    return 'Runtime Error'


# ---------------------------------------------------------------------------
# Signature Normalization
# ---------------------------------------------------------------------------

def normalize_signature(message: str) -> str:
    """Replace volatile parts (timestamps, IPs, IDs) to produce a stable signature."""
    sig = message
    for pattern, replacement in SIGNATURE_REPLACEMENTS:
        sig = pattern.sub(replacement, sig)
    return sig[:200]


# ---------------------------------------------------------------------------
# Noise Filtering
# ---------------------------------------------------------------------------

def is_noise(entry: LogEntry, context: 'LogContext') -> bool:
    """Return True if the entry should be filtered out as noise."""
    for pattern in NOISE_PATTERNS:
        if pattern.match(entry.raw_line):
            return True

    if entry.level in ('INFO', 'DEBUG'):
        msg_lower = entry.message.lower()
        if any(word in msg_lower for word in BENIGN_KEYWORDS):
            return True

    if context.is_startup_phase(entry):
        if entry.level in ('DEBUG', 'INFO'):
            return True
        if entry.level == 'ERROR' and 'connection refused' in entry.message.lower():
            return True

    if RETRY_RE.search(entry.message):
        sig = normalize_signature(entry.message)
        if context.get_error_count(sig) > 5:
            return True

    return False


# ---------------------------------------------------------------------------
# Failure Detection
# ---------------------------------------------------------------------------

def is_real_failure(entry: LogEntry, context: 'LogContext') -> bool:
    """Return True if the entry represents a genuine runtime failure."""
    msg_lower = entry.message.lower()

    # FATAL/PANIC with actual error context (not just the word in help text)
    if entry.level in ('FATAL', 'PANIC'):
        return any(indicator in msg_lower for indicator in FATAL_INDICATORS)

    # ERROR level with actionable error context
    if entry.level == 'ERROR':
        if context.is_startup_phase(entry):
            sig = normalize_signature(entry.message)
            if context.get_error_count(sig) < 10:
                return False
        return any(indicator in msg_lower for indicator in ERROR_INDICATORS)

    return False


# ---------------------------------------------------------------------------
# Log Context (stateful -- tracks time range and error counts)
# ---------------------------------------------------------------------------

class LogContext:
    """Tracks time boundaries and error signature counts across all parsed entries."""

    def __init__(self, startup_window_minutes: int = 10):
        self.entries: List[LogEntry] = []
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.startup_window = timedelta(minutes=startup_window_minutes)
        self.error_signatures: Dict[str, List[LogEntry]] = defaultdict(list)

    def add_entry(self, entry: LogEntry) -> None:
        ts = entry.timestamp
        if ts:
            if self.start_time is None or ts < self.start_time:
                self.start_time = ts
            if self.end_time is None or ts > self.end_time:
                self.end_time = ts

        self.entries.append(entry)

        if entry.level in ('ERROR', 'FATAL', 'PANIC'):
            sig = normalize_signature(entry.message)
            self.error_signatures[sig].append(entry)

    def is_startup_phase(self, entry: LogEntry) -> bool:
        if not self.start_time or not entry.timestamp:
            return False
        return entry.timestamp - self.start_time < self.startup_window

    def get_error_count(self, signature: str) -> int:
        return len(self.error_signatures.get(signature, []))


# ---------------------------------------------------------------------------
# Failure Clustering
# ---------------------------------------------------------------------------

SEVERITY_SCORES = {'FATAL': 100, 'PANIC': 100, 'ERROR': 70, 'WARN': 40}


class FailureClusterer:
    """Groups related failure entries by service, time window, and error signature."""

    def __init__(self, time_window_minutes: int = 5):
        self.time_window = timedelta(minutes=time_window_minutes)

    def cluster(self, failures: List[LogEntry]) -> List[FailureCluster]:
        if not failures:
            return []

        clusters: List[FailureCluster] = []
        processed: set = set()

        for i, entry in enumerate(failures):
            if i in processed:
                continue

            related = [entry]
            seen_files: set = set()
            code_hints: List[Dict] = []

            if entry.source_file:
                seen_files.add(entry.source_file)
                code_hints.append({
                    'file': entry.source_file,
                    'line': entry.source_line,
                    'context': entry.message[:100],
                })

            for j, other in enumerate(failures[i + 1:], start=i + 1):
                if j in processed:
                    continue
                if self._are_related(entry, other):
                    related.append(other)
                    processed.add(j)
                    if other.source_file and other.source_file not in seen_files:
                        seen_files.add(other.source_file)
                        code_hints.append({
                            'file': other.source_file,
                            'line': other.source_line,
                            'context': other.message[:100],
                        })

            processed.add(i)
            clusters.append(self._build_cluster(related, code_hints))

        clusters.sort(key=lambda c: c.severity, reverse=True)
        return clusters

    def _are_related(self, e1: LogEntry, e2: LogEntry) -> bool:
        if e1.service != e2.service:
            return False
        if e1.timestamp and e2.timestamp:
            if abs(e1.timestamp - e2.timestamp) > self.time_window:
                return False
        return get_error_signature(e1) == get_error_signature(e2)

    @staticmethod
    def _build_cluster(entries: List[LogEntry],
                       code_hints: List[Dict]) -> FailureCluster:
        entries_sorted = sorted(entries, key=lambda e: e.timestamp or datetime.min)
        signature = get_error_signature(entries[0])

        max_score = max(SEVERITY_SCORES.get(e.level, 0) for e in entries)
        if len(entries) > 20:
            max_score += 15
        severity = min(100, max_score)

        return FailureCluster(
            id=f"F{hash(signature) % 1000:03d}",
            severity=severity,
            service=entries[0].service,
            error_type=get_error_type(entries[0]),
            first_seen=entries_sorted[0].timestamp or datetime.now(),
            last_seen=entries_sorted[-1].timestamp or datetime.now(),
            occurrences=len(entries),
            sample_logs=entries[:3],
            error_pattern=signature,
            category=entries[0].category,
            code_hints=code_hints[:5],
        )


# ---------------------------------------------------------------------------
# Report Helpers
# ---------------------------------------------------------------------------

def cluster_to_dict(cluster: FailureCluster, *, include_timing: bool = True) -> Dict:
    """Convert a FailureCluster to a JSON-serializable dict."""
    result = {
        'id': cluster.id,
        'severity': cluster.severity,
        'service': cluster.service,
        'category': cluster.category.value,
        'error_type': cluster.error_type,
        'occurrences': cluster.occurrences,
    }
    if include_timing:
        result['first_seen'] = cluster.first_seen.isoformat()
        result['last_seen'] = cluster.last_seen.isoformat()
        result['error_pattern'] = cluster.error_pattern
        result['sample_messages'] = [e.message[:150] for e in cluster.sample_logs]
    result['code_hints'] = cluster.code_hints
    return result


# ---------------------------------------------------------------------------
# Main Orchestrator
# ---------------------------------------------------------------------------

class LogAnalyzer:
    """Parses log files, detects real failures, clusters them, and reports results."""

    def __init__(self, debug_dir: str):
        self.debug_dir = Path(debug_dir)
        self.logs_dir = self.debug_dir / "logs"
        self.context = LogContext()
        self.clusterer = FailureClusterer()

        self.categorized_logs: Dict[LogCategory, List[LogEntry]] = {
            cat: [] for cat in LogCategory
        }
        self.failures: List[LogEntry] = []
        self.failure_clusters: List[FailureCluster] = []

    # -- Parsing ------------------------------------------------------------

    def parse_all_logs(self) -> None:
        print(f"Scanning logs in {self.logs_dir}...\n")

        log_files = list(self.logs_dir.rglob("*.log"))
        print(f"Found {len(log_files)} log files\n")

        for log_file in log_files:
            self._parse_file(log_file)

        print(f"\nParsed {len(self.context.entries):,} log entries")
        for cat in LogCategory:
            print(f"   {cat.value.capitalize()}: {len(self.categorized_logs[cat]):,}")

    def _parse_file(self, file_path: Path) -> None:
        rel_path = str(file_path.relative_to(self.debug_dir))
        category = categorize_log_path(rel_path)
        service = _extract_service_name(rel_path)

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    entry = parse_line(line, rel_path, service, category)
                    if entry:
                        self.categorized_logs[category].append(entry)
                        self.context.add_entry(entry)
        except Exception as e:
            print(f"Warning: error parsing {file_path}: {e}")

    # -- Failure Detection --------------------------------------------------

    def detect_failures(self) -> None:
        print("\nDetecting real failures...\n")

        for entry in self.context.entries:
            if is_noise(entry, self.context):
                continue
            if is_real_failure(entry, self.context):
                self.failures.append(entry)

        print(f"Found {len(self.failures)} real failures")

        self.failure_clusters = self.clusterer.cluster(self.failures)
        print(f"Clustered into {len(self.failure_clusters)} groups\n")

    # -- Reporting ----------------------------------------------------------

    def generate_report(self) -> Dict:
        critical = [c for c in self.failure_clusters if c.severity >= 70][:10]

        grouped: Dict[str, List[Dict]] = {cat.value: [] for cat in LogCategory}
        for cluster in self.failure_clusters:
            grouped[cluster.category.value].append({
                'id': cluster.id,
                'service': cluster.service,
                'error_type': cluster.error_type,
                'occurrences': cluster.occurrences,
                'severity': cluster.severity,
            })

        return {
            'summary': {
                'total_logs': len(self.context.entries),
                'time_range': {
                    'start': self.context.start_time.isoformat() if self.context.start_time else None,
                    'end': self.context.end_time.isoformat() if self.context.end_time else None,
                },
                'categories': {
                    cat.value: len(logs) for cat, logs in self.categorized_logs.items()
                },
                'failures_detected': len(self.failures),
                'failure_clusters': len(self.failure_clusters),
            },
            'critical_failures': [
                {
                    **cluster_to_dict(c, include_timing=False),
                    'time_span': str(c.last_seen - c.first_seen),
                    'sample_message': c.sample_logs[0].message[:200] if c.sample_logs else '',
                }
                for c in critical
            ],
            'failures_by_category': grouped,
            'top_failure_clusters': [
                cluster_to_dict(c) for c in self.failure_clusters[:20]
            ],
        }

    def print_summary(self) -> None:
        print("\n" + "=" * 80)
        print("LOG ANALYSIS SUMMARY")
        print("=" * 80)

        report = self.generate_report()
        summary = report['summary']

        print(f"\nOverview:")
        print(f"   Total logs: {summary['total_logs']:,}")
        print(f"   Real failures: {summary['failures_detected']:,}")
        print(f"   Failure clusters: {summary['failure_clusters']}")

        print(f"\nBy Category:")
        for cat, count in summary['categories'].items():
            failures = len(report['failures_by_category'][cat])
            print(f"   {cat.capitalize()}: {count:,} logs, {failures} failure clusters")

        critical = report['critical_failures']
        if critical:
            print(f"\nCritical Failures ({len(critical)}):\n")
            for f in critical:
                print(f"   [{f['id']}] {f['error_type']} (Severity: {f['severity']})")
                print(f"   |-- Service: {f['service']} ({f['category']})")
                print(f"   |-- Occurrences: {f['occurrences']}x over {f['time_span']}")
                print(f"   |-- Message: {f['sample_message'][:120]}...")
                if f['code_hints']:
                    print(f"   +-- Code locations:")
                    for hint in f['code_hints'][:3]:
                        print(f"       * {hint['file']}:{hint['line']}")
                print()

        print("=" * 80)


# ---------------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------------

def _extract_service_name(file_path: str) -> str:
    """Extract service name from the log file path."""
    parts = Path(file_path).parts
    if 'k8_infra' in parts:
        idx = parts.index('k8_infra')
        if idx + 2 < len(parts):
            return parts[idx + 2]
    return Path(file_path).parent.name


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    debug_dir = sys.argv[1] if len(sys.argv) > 1 else "/Users/nmudivar/Projects/work/debug"

    print(f"\nLog Parser v2")
    print(f"Debug directory: {debug_dir}\n")

    analyzer = LogAnalyzer(debug_dir)
    analyzer.parse_all_logs()
    analyzer.detect_failures()
    analyzer.print_summary()

    report = analyzer.generate_report()
    output_file = Path(debug_dir) / "data" / "log_analysis_v2.json"
    output_file.parent.mkdir(exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump(report, f, indent=2)

    print(f"\nDetailed report: {output_file}\n")


if __name__ == "__main__":
    main()
