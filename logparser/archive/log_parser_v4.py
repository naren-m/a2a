#!/usr/bin/env python3
"""
Log Parser v4 - Smart Noise Filtering with Simple Grouping

Improvements:
1. No RCA - just report real failures
2. Detect and filter reconciliation/retry loops
3. Group by time window + component
4. Track code locations (file:line) for debugging
"""

import re
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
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
class FailureGroup:
    """Simple grouping of related failures - no causality inference."""
    id: str
    service: str
    error_pattern: str
    time_window_start: datetime
    time_window_end: datetime
    occurrences: int
    sample_messages: List[str]
    code_locations: List[Dict]  # file:line references
    category: LogCategory


# ---------------------------------------------------------------------------
# Retry Pattern Detection
# ---------------------------------------------------------------------------

class RetryDetector:
    """Detects reconciliation loops and retry patterns."""

    def __init__(self, interval_tolerance_seconds: int = 3):
        self.interval_tolerance = timedelta(seconds=interval_tolerance_seconds)

    def is_retry_loop(self, entries: List[LogEntry]) -> bool:
        """
        Detect if errors are part of a retry/reconciliation loop.

        Indicators:
        - Same error message repeating at regular intervals
        - Intervals typically 5-60 seconds
        """
        if len(entries) < 3:
            return False

        # Sort by timestamp
        sorted_entries = sorted(
            [e for e in entries if e.timestamp],
            key=lambda e: e.timestamp
        )

        if len(sorted_entries) < 3:
            return False

        # Calculate intervals between consecutive errors
        intervals = []
        for i in range(len(sorted_entries) - 1):
            interval = sorted_entries[i + 1].timestamp - sorted_entries[i].timestamp
            intervals.append(interval.total_seconds())

        if not intervals:
            return False

        # Check if intervals are consistent (within tolerance)
        avg_interval = sum(intervals) / len(intervals)

        # Typical retry intervals: 5-60 seconds
        if not (5 <= avg_interval <= 60):
            return False

        # Check consistency - most intervals should be close to average
        consistent_count = sum(
            1 for interval in intervals
            if abs(interval - avg_interval) <= self.interval_tolerance.total_seconds()
        )

        consistency_ratio = consistent_count / len(intervals)

        # If >70% of intervals are consistent, it's likely a retry loop
        return consistency_ratio > 0.7


# ---------------------------------------------------------------------------
# Startup Phase Detection
# ---------------------------------------------------------------------------

class StartupDetector:
    """Detects startup/initialization phase errors."""

    def __init__(self, startup_window_minutes: int = 30):
        self.startup_window = timedelta(minutes=startup_window_minutes)

    def is_startup_error(self, entry: LogEntry, log_start_time: datetime) -> bool:
        """Check if error occurred during startup phase."""
        if not entry.timestamp or not log_start_time:
            return False

        time_since_start = entry.timestamp - log_start_time
        return time_since_start <= self.startup_window


# ---------------------------------------------------------------------------
# Constants (from v2/v3)
# ---------------------------------------------------------------------------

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
    '%Y-%m-%dT%H:%M:%S',
]

LEVEL_PATTERNS = [
    (re.compile(r'\bFATAL\b', re.IGNORECASE),          'FATAL'),
    (re.compile(r'\bPANIC\b', re.IGNORECASE),          'PANIC'),
    (re.compile(r'\[ERR\]|\bERROR\b', re.IGNORECASE),  'ERROR'),
    (re.compile(r'\bWARN\b', re.IGNORECASE),            'WARN'),
    (re.compile(r'\bINFO\b', re.IGNORECASE),            'INFO'),
    (re.compile(r'\bDEBUG\b', re.IGNORECASE),           'DEBUG'),
]

NOISE_PATTERNS = [
    re.compile(r'^--\w+'),
    re.compile(r'^\s+--'),
    re.compile(r'Usage:'),
    re.compile(r'^\s+\w+\s+\w+\s+\w+.*\s+#'),
    re.compile(r'^\[?\d+\]?\s*$'),
    re.compile(r'^=+$'),
    re.compile(r'^-+$'),
]

BENIGN_KEYWORDS = frozenset([
    'successfully', 'completed', 'started', 'initialized',
    'ready', 'healthy', 'created', 'loaded',
])

ERROR_INDICATORS = [
    'failed to', 'unable to', 'error:', 'exception:',
    'could not', 'cannot', 'timeout', 'denied',
]

STANDARD_LOG_RE = re.compile(
    r'^(\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})\s+\[(\w+)\]\s+(.+)$'
)

CODE_HINT_RE = re.compile(r'([a-zA-Z0-9_/.-]+\.(go|py|js|ts|java|cpp|c)):(\d+)')

SIGNATURE_REPLACEMENTS = [
    (re.compile(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[.\d]*Z?'), '<TS>'),
    (re.compile(r'\d+\.\d+\.\d+\.\d+'),                           '<IP>'),
    (re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b'), '<UUID>'),
    (re.compile(r':\d+'),                                          ':<PORT>'),
    (re.compile(r'\b[0-9a-f]{8,}\b'),                             '<HEX>'),
]

K8S_MARKERS = ('/k8/', 'kube-', 'pods/', 'csi-')
INFRA_MARKERS = ('/k8_infra/', 'apigw', 'spm', 'redis', 'tyk', 'srms')


# ---------------------------------------------------------------------------
# Parsing Helpers
# ---------------------------------------------------------------------------

def categorize_log_path(file_path: str) -> LogCategory:
    path = file_path.lower()
    if any(marker in path for marker in K8S_MARKERS):
        return LogCategory.K8S
    if any(marker in path for marker in INFRA_MARKERS):
        return LogCategory.INFRA
    return LogCategory.APP


def parse_timestamp(ts_str: str) -> Optional[datetime]:
    clean = ts_str.split('.')[0].rstrip('Z') if '.' in ts_str else ts_str.rstrip('Z')
    for fmt in TIMESTAMP_FORMATS:
        try:
            return datetime.strptime(clean, fmt.rstrip('Z'))
        except ValueError:
            continue
    return None


def extract_level(line: str, json_data: Optional[Dict] = None) -> str:
    if json_data and 'level' in json_data:
        return json_data['level'].upper()
    for pattern, level in LEVEL_PATTERNS:
        if pattern.search(line):
            return level
    return 'INFO'


def extract_code_hints(line: str) -> List[Dict]:
    """Extract file:line references for debugging."""
    seen = set()
    hints = []
    for match in CODE_HINT_RE.finditer(line):
        file_name = match.group(1)
        line_num = int(match.group(3))
        key = (file_name, line_num)
        if key not in seen:
            seen.add(key)
            hints.append({
                'file': file_name,
                'line': line_num
            })
    return hints


def parse_line(line: str, file_path: str, service: str,
               category: LogCategory) -> Optional[LogEntry]:
    line = line.strip()
    if not line:
        return None

    timestamp = None
    level = 'INFO'
    message = line
    metadata = {}

    # Try JSON parsing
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

    # Try standard format
    if not timestamp:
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


def normalize_signature(message: str) -> str:
    """Normalize message for grouping - remove volatile data."""
    sig = message
    for pattern, replacement in SIGNATURE_REPLACEMENTS:
        sig = pattern.sub(replacement, sig)
    return sig[:200]


def match_error_pattern(message: str) -> Optional[str]:
    """Extract error pattern for grouping."""
    msg = message.lower()
    for test, sig, label in ERROR_PATTERNS:
        if test(msg):
            return sig

    # Extract key words for pattern
    words = re.findall(r'\b\w+\b', msg)
    return '_'.join(words[:4]) if words else 'unknown'


# ---------------------------------------------------------------------------
# Noise Filtering
# ---------------------------------------------------------------------------

def is_basic_noise(entry: LogEntry) -> bool:
    """Filter basic noise patterns."""
    # Known noise patterns
    for pattern in NOISE_PATTERNS:
        if pattern.match(entry.raw_line):
            return True

    # Benign info/debug messages
    if entry.level in ('INFO', 'DEBUG'):
        msg_lower = entry.message.lower()
        if any(word in msg_lower for word in BENIGN_KEYWORDS):
            return True

    return False


def is_real_error(entry: LogEntry) -> bool:
    """Check if entry represents a real error."""
    if entry.level not in ('ERROR', 'FATAL', 'PANIC'):
        return False

    msg_lower = entry.message.lower()
    return any(indicator in msg_lower for indicator in ERROR_INDICATORS)


# ---------------------------------------------------------------------------
# Grouping Logic
# ---------------------------------------------------------------------------

class FailureGrouper:
    """Group failures by time window and component."""

    def __init__(self, time_window_minutes: int = 5):
        self.time_window = timedelta(minutes=time_window_minutes)
        self.retry_detector = RetryDetector()
        self.startup_detector = StartupDetector()

    def group_failures(self, entries: List[LogEntry],
                      log_start_time: Optional[datetime]) -> List[FailureGroup]:
        """
        Group failures by:
        1. Service (component)
        2. Error pattern
        3. Time window

        Filter out:
        - Retry/reconciliation loops
        - Startup transients (if they're retry loops)
        """
        # Group by service + error pattern
        groups: Dict[Tuple[str, str], List[LogEntry]] = defaultdict(list)

        for entry in entries:
            pattern = normalize_signature(entry.message)
            key = (entry.service, pattern)
            groups[key].append(entry)

        # Process each group
        failure_groups = []
        filtered_count = 0

        for (service, pattern), group_entries in groups.items():
            # Check if it's a retry loop
            if self.retry_detector.is_retry_loop(group_entries):
                # Filter out retry loops
                filtered_count += len(group_entries)
                continue

            # Check if all errors are in startup phase and look like transients
            if log_start_time:
                all_startup = all(
                    self.startup_detector.is_startup_error(e, log_start_time)
                    for e in group_entries if e.timestamp
                )
                if all_startup and len(group_entries) < 10:
                    # Likely startup transient, filter out
                    filtered_count += len(group_entries)
                    continue

            # Create failure group
            failure_groups.append(self._build_group(service, pattern, group_entries))

        print(f"Filtered {filtered_count} retry/startup errors")

        # Sort by occurrence count
        failure_groups.sort(key=lambda g: g.occurrences, reverse=True)

        return failure_groups

    def _build_group(self, service: str, pattern: str,
                    entries: List[LogEntry]) -> FailureGroup:
        """Build a failure group from entries."""
        sorted_entries = sorted(
            [e for e in entries if e.timestamp],
            key=lambda e: e.timestamp
        )

        if not sorted_entries:
            sorted_entries = entries

        # Collect code locations
        code_locations = []
        seen_locations = set()

        for entry in entries:
            if entry.source_file and entry.source_line:
                key = (entry.source_file, entry.source_line)
                if key not in seen_locations:
                    seen_locations.add(key)
                    code_locations.append({
                        'file': entry.source_file,
                        'line': entry.source_line,
                        'context': entry.message[:100]
                    })

        # Get time window
        if sorted_entries and sorted_entries[0].timestamp:
            time_start = sorted_entries[0].timestamp
            time_end = sorted_entries[-1].timestamp
        else:
            time_start = datetime.now()
            time_end = datetime.now()

        # Get sample messages (unique)
        seen_messages = set()
        sample_messages = []
        for entry in entries[:10]:
            normalized = normalize_signature(entry.message)
            if normalized not in seen_messages:
                seen_messages.add(normalized)
                sample_messages.append(entry.message[:150])

        return FailureGroup(
            id=f"FG{hash(service + pattern) % 10000:04d}",
            service=service,
            error_pattern=match_error_pattern(entries[0].message),
            time_window_start=time_start,
            time_window_end=time_end,
            occurrences=len(entries),
            sample_messages=sample_messages[:5],
            code_locations=code_locations[:10],
            category=entries[0].category
        )


# ---------------------------------------------------------------------------
# Main Analyzer
# ---------------------------------------------------------------------------

class LogAnalyzer:
    """Parse logs, filter noise, group real failures."""

    def __init__(self, debug_dir: str):
        self.debug_dir = Path(debug_dir)
        self.logs_dir = self.debug_dir / "logs"

        self.all_entries: List[LogEntry] = []
        self.error_entries: List[LogEntry] = []
        self.failure_groups: List[FailureGroup] = []

        self.log_start_time: Optional[datetime] = None
        self.log_end_time: Optional[datetime] = None

        self.grouper = FailureGrouper()

    def parse_all_logs(self) -> None:
        """Parse all log files."""
        print(f"Scanning logs in {self.logs_dir}...\n")

        log_files = list(self.logs_dir.rglob("*.log"))
        print(f"Found {len(log_files)} log files\n")

        for log_file in log_files:
            self._parse_file(log_file)

        print(f"Parsed {len(self.all_entries):,} log entries")
        print(f"Time range: {self.log_start_time} to {self.log_end_time}\n")

    def _parse_file(self, file_path: Path) -> None:
        """Parse a single log file."""
        rel_path = str(file_path.relative_to(self.debug_dir))
        category = categorize_log_path(rel_path)
        service = self._extract_service_name(rel_path)

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    entry = parse_line(line, rel_path, service, category)
                    if entry:
                        self.all_entries.append(entry)

                        # Track time range
                        if entry.timestamp:
                            if not self.log_start_time or entry.timestamp < self.log_start_time:
                                self.log_start_time = entry.timestamp
                            if not self.log_end_time or entry.timestamp > self.log_end_time:
                                self.log_end_time = entry.timestamp
        except Exception as e:
            print(f"Warning: error parsing {file_path}: {e}")

    def filter_errors(self) -> None:
        """Filter for real errors (not noise, not reconciliation loops)."""
        print("Filtering for real errors...\n")

        for entry in self.all_entries:
            # Skip basic noise
            if is_basic_noise(entry):
                continue

            # Keep real errors
            if is_real_error(entry):
                self.error_entries.append(entry)

        print(f"Found {len(self.error_entries)} error entries (before retry filtering)")

    def group_failures(self) -> None:
        """Group failures by time window and component."""
        print("Grouping failures...\n")

        self.failure_groups = self.grouper.group_failures(
            self.error_entries,
            self.log_start_time
        )

        print(f"Created {len(self.failure_groups)} failure groups\n")

    def generate_report(self) -> Dict:
        """Generate simple failure report."""
        return {
            'summary': {
                'total_logs': len(self.all_entries),
                'error_entries': len(self.error_entries),
                'failure_groups': len(self.failure_groups),
                'time_range': {
                    'start': self.log_start_time.isoformat() if self.log_start_time else None,
                    'end': self.log_end_time.isoformat() if self.log_end_time else None,
                }
            },
            'failure_groups': [
                {
                    'id': group.id,
                    'service': group.service,
                    'category': group.category.value,
                    'error_pattern': group.error_pattern,
                    'occurrences': group.occurrences,
                    'time_window': {
                        'start': group.time_window_start.isoformat(),
                        'end': group.time_window_end.isoformat(),
                        'duration_minutes': int((group.time_window_end - group.time_window_start).total_seconds() / 60),
                    },
                    'sample_messages': group.sample_messages,
                    'code_locations': group.code_locations,
                }
                for group in self.failure_groups
            ]
        }

    def print_summary(self) -> None:
        """Print summary of findings."""
        print("\n" + "=" * 100)
        print("FAILURE ANALYSIS - Real Errors Only (No RCA)")
        print("=" * 100)

        report = self.generate_report()
        summary = report['summary']

        print(f"\nSummary:")
        print(f"  Total logs parsed: {summary['total_logs']:,}")
        print(f"  Error entries found: {summary['error_entries']:,}")
        print(f"  Real failure groups: {summary['failure_groups']}")

        if self.failure_groups:
            print(f"\nTop Failure Groups:\n")

            for i, group in enumerate(self.failure_groups[:20], 1):
                duration = int((group.time_window_end - group.time_window_start).total_seconds() / 60)

                print(f"{i}. [{group.id}] {group.service} - {group.error_pattern}")
                print(f"   Category: {group.category.value}")
                print(f"   Occurrences: {group.occurrences}")
                print(f"   Time: {group.time_window_start} to {group.time_window_end} ({duration} min)")

                if group.sample_messages:
                    print(f"   Sample: {group.sample_messages[0][:120]}...")

                if group.code_locations:
                    print(f"   Code locations:")
                    for loc in group.code_locations[:3]:
                        print(f"     - {loc['file']}:{loc['line']}")

                print()

        print("=" * 100)

    @staticmethod
    def _extract_service_name(file_path: str) -> str:
        """Extract service name from log file path."""
        parts = Path(file_path).parts

        # Try k8_infra pattern
        if 'k8_infra' in parts:
            idx = parts.index('k8_infra')
            if idx + 2 < len(parts):
                return parts[idx + 2]

        # Get filename without extension
        name = Path(file_path).stem

        # Clean up common suffixes
        for suffix in ['-diag', '.log', '-controller']:
            name = name.replace(suffix, '')

        return name


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    debug_dir = sys.argv[1] if len(sys.argv) > 1 else "/Users/nmudivar/Projects/work/debug"

    print(f"\nLog Parser v4 - Smart Noise Filtering")
    print(f"Debug directory: {debug_dir}\n")

    analyzer = LogAnalyzer(debug_dir)
    analyzer.parse_all_logs()
    analyzer.filter_errors()
    analyzer.group_failures()
    analyzer.print_summary()

    # Save report
    report = analyzer.generate_report()
    output_file = Path(debug_dir) / "data" / "log_analysis_v4.json"
    output_file.parent.mkdir(exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump(report, f, indent=2)

    print(f"\nDetailed report: {output_file}\n")


if __name__ == "__main__":
    main()
