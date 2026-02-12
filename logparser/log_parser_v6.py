#!/usr/bin/env python3
"""
Log Parser v6 - Intelligent Log Analysis

Core parsing, data model, and failure grouping for log analysis.
Enhancement modules (confidence scoring, impact assessment, prediction,
baseline learning, correlation discovery) are in separate files.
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
# Serialization Helpers
# ---------------------------------------------------------------------------

def _add_optional_fields(target: Dict, **fields) -> None:
    """Add fields to a dict only when their values are truthy."""
    for key, value in fields.items():
        if value:
            target[key] = value.to_dict() if hasattr(value, 'to_dict') else value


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

    def to_dict(self) -> Dict:
        """Convert to JSON-serializable dict."""
        return {
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'level': self.level,
            'message': self.message,
            'service': self.service,
            'file_path': self.file_path,
            'category': self.category.value,
            'raw_line': self.raw_line,
            'source_file': self.source_file,
            'source_line': self.source_line,
        }


@dataclass
class ErrorContext:
    """Error with surrounding context lines."""
    error_entry: LogEntry
    context_before: List[str] = field(default_factory=list)  # Lines before error
    context_after: List[str] = field(default_factory=list)   # Lines after error

    def to_dict(self) -> Dict:
        """Convert to JSON-serializable dict."""
        return {
            'error': self.error_entry.to_dict(),
            'context_before': self.context_before,
            'context_after': self.context_after,
        }


@dataclass
class FailureGroup:
    """Group of related failures with full context."""
    id: str
    service: str
    error_pattern: str
    time_window_start: datetime
    time_window_end: datetime
    occurrences: int
    category: LogCategory

    # Enhanced tracking (v5)
    all_occurrences: List[LogEntry] = field(default_factory=list)  # All error entries
    sample_with_context: List[ErrorContext] = field(default_factory=list)  # Samples with context
    code_locations: List[Dict] = field(default_factory=list)

    # New v6 enhancements
    confidence_score: Optional[float] = None
    confidence_breakdown: Optional['ConfidenceBreakdown'] = None
    impact_metrics: Optional['ImpactMetrics'] = None
    anomaly_status: Optional['AnomalyStatus'] = None
    predictions: Optional['Predictions'] = None

    def to_dict(self) -> Dict:
        """Convert to JSON-serializable dict."""
        result = {
            'id': self.id,
            'service': self.service,
            'error_pattern': self.error_pattern,
            'category': self.category.value,
            'occurrences': self.occurrences,
            'time_window': {
                'start': self.time_window_start.isoformat(),
                'end': self.time_window_end.isoformat(),
                'duration_minutes': int((self.time_window_end - self.time_window_start).total_seconds() / 60),
            },
            'sample_errors_with_context': [
                ctx.to_dict() for ctx in self.sample_with_context[:5]
            ],
            'code_locations': self.code_locations,
        }

        if self.confidence_score is not None:
            result['confidence_score'] = round(self.confidence_score, 1)

        _add_optional_fields(result,
            confidence_breakdown=self.confidence_breakdown,
            impact_metrics=self.impact_metrics,
            anomaly_status=self.anomaly_status,
            predictions=self.predictions,
        )

        return result


@dataclass
class ConfidenceBreakdown:
    """Breakdown of confidence score components."""
    repetition_consistency: float  # 0-100
    signature_stability: float     # 0-100
    code_specificity: float        # 0-100
    service_impact: float          # 0-100

    def to_dict(self) -> Dict:
        return {
            'repetition_consistency': round(self.repetition_consistency, 1),
            'signature_stability': round(self.signature_stability, 1),
            'code_specificity': round(self.code_specificity, 1),
            'service_impact': round(self.service_impact, 1)
        }


@dataclass
class ImpactMetrics:
    """Impact assessment beyond occurrence counts."""
    impact_score: float              # 0-100
    duration_minutes: int
    error_rate_per_min: float
    service_tier: int                # 1-4 (1=critical, 4=low)
    blocked_operations: List[str] = field(default_factory=list)
    cascade_risk: str = "unknown"   # low|medium|high|unknown

    def to_dict(self) -> Dict:
        return {
            'impact_score': round(self.impact_score, 1),
            'duration_minutes': self.duration_minutes,
            'error_rate_per_min': round(self.error_rate_per_min, 2),
            'service_tier': self.service_tier,
            'blocked_operations': self.blocked_operations,
            'cascade_risk': self.cascade_risk
        }


@dataclass
class PredictionFlag:
    """Individual prediction warning."""
    type: str           # error_rate_acceleration|cascading_failure|etc
    severity: str       # warning|critical
    confidence: float   # 0-100
    message: str
    time_window: Optional[str] = None
    affected_services: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        result = {
            'type': self.type,
            'severity': self.severity,
            'confidence': round(self.confidence, 1),
            'message': self.message,
        }
        _add_optional_fields(result,
            time_window=self.time_window,
            affected_services=self.affected_services,
        )
        return result


@dataclass
class CorrelationWarning:
    """Warning about known correlation pattern."""
    correlation_id: str
    message: str
    correlation_strength: float  # 0-1
    action: Optional[str] = None

    def to_dict(self) -> Dict:
        result = {
            'correlation_id': self.correlation_id,
            'message': self.message,
            'correlation_strength': round(self.correlation_strength, 2),
        }
        _add_optional_fields(result, action=self.action)
        return result


@dataclass
class Predictions:
    """All predictions for a failure group."""
    flags: List[PredictionFlag] = field(default_factory=list)
    correlation_warnings: List[CorrelationWarning] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return {
            'flags': [f.to_dict() for f in self.flags],
            'correlation_warnings': [w.to_dict() for w in self.correlation_warnings]
        }


@dataclass
class AnomalyStatus:
    """Anomaly detection results."""
    classification: str  # normal|elevated|high|anomalous|insufficient_data
    baseline_comparison: Optional[Dict] = None
    severity: str = "unknown"  # low|medium|high|critical|unknown
    message: str = ""

    def to_dict(self) -> Dict:
        result = {
            'classification': self.classification,
            'severity': self.severity,
        }
        _add_optional_fields(result,
            baseline_comparison=self.baseline_comparison,
            message=self.message,
        )
        return result


# ---------------------------------------------------------------------------
# Context Extractor
# ---------------------------------------------------------------------------

class ContextExtractor:
    """Extract context lines around errors."""

    def __init__(self, lines_before: int = 5, lines_after: int = 5):
        self.lines_before = lines_before
        self.lines_after = lines_after
        # Cache: file_path -> list of raw lines
        self.file_cache: Dict[str, List[str]] = {}

    def extract_context(self, error_entry: LogEntry, debug_dir: Path) -> ErrorContext:
        """Extract context lines around an error."""
        file_path = debug_dir / error_entry.file_path

        # Load file into cache if needed
        if str(file_path) not in self.file_cache:
            try:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    self.file_cache[str(file_path)] = f.readlines()
            except Exception:
                return ErrorContext(error_entry=error_entry)

        lines = self.file_cache[str(file_path)]

        # Find the error line
        error_line_idx = None
        for idx, line in enumerate(lines):
            if line.strip() == error_entry.raw_line.strip():
                error_line_idx = idx
                break

        if error_line_idx is None:
            # Couldn't find exact match, return without context
            return ErrorContext(error_entry=error_entry)

        # Extract context
        start_idx = max(0, error_line_idx - self.lines_before)
        end_idx = min(len(lines), error_line_idx + self.lines_after + 1)

        context_before = [lines[i].rstrip() for i in range(start_idx, error_line_idx)]
        context_after = [lines[i].rstrip() for i in range(error_line_idx + 1, end_idx)]

        return ErrorContext(
            error_entry=error_entry,
            context_before=context_before,
            context_after=context_after
        )


# ---------------------------------------------------------------------------
# Retry Pattern Detection
# ---------------------------------------------------------------------------

class RetryDetector:
    """Detects reconciliation loops and retry patterns."""

    def __init__(self, interval_tolerance_seconds: int = 3):
        self.interval_tolerance = timedelta(seconds=interval_tolerance_seconds)

    def is_retry_loop(self, entries: List[LogEntry]) -> bool:
        """Detect if errors are part of a retry/reconciliation loop."""
        if len(entries) < 3:
            return False

        sorted_entries = sorted(
            [e for e in entries if e.timestamp],
            key=lambda e: e.timestamp
        )

        if len(sorted_entries) < 3:
            return False

        intervals = []
        for i in range(len(sorted_entries) - 1):
            interval = sorted_entries[i + 1].timestamp - sorted_entries[i].timestamp
            intervals.append(interval.total_seconds())

        if not intervals:
            return False

        avg_interval = sum(intervals) / len(intervals)

        if not (5 <= avg_interval <= 60):
            return False

        consistent_count = sum(
            1 for interval in intervals
            if abs(interval - avg_interval) <= self.interval_tolerance.total_seconds()
        )

        consistency_ratio = consistent_count / len(intervals)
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
# Constants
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

# Service criticality tiers (shared across confidence scoring and impact assessment)
TIER_1_SERVICES = frozenset({
    'kubese-admission', 'kube-apiserver', 'etcd',
    'kube-controller-manager', 'kube-scheduler',
})
TIER_2_SERVICES = frozenset({
    'cachemgr', 'apigwmgr', 'sp-controller',
    'dg-manager', 'topo-svc',
})
TIER_3_SERVICES = frozenset({
    'bifrost', 'csi', 'cw-inventory', 'cw-swim',
})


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
    """Normalize message for grouping."""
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

    words = re.findall(r'\b\w+\b', msg)
    return '_'.join(words[:4]) if words else 'unknown'


def is_basic_noise(entry: LogEntry) -> bool:
    """Filter basic noise patterns."""
    for pattern in NOISE_PATTERNS:
        if pattern.match(entry.raw_line):
            return True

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

    def __init__(self, time_window_minutes: int = 5, debug_dir: Optional[Path] = None):
        self.time_window = timedelta(minutes=time_window_minutes)
        self.retry_detector = RetryDetector()
        self.startup_detector = StartupDetector()
        self.context_extractor = ContextExtractor() if debug_dir else None
        self.debug_dir = debug_dir

    def group_failures(self, entries: List[LogEntry],
                      log_start_time: Optional[datetime]) -> List[FailureGroup]:
        """Group failures and extract context."""
        groups: Dict[Tuple[str, str], List[LogEntry]] = defaultdict(list)

        for entry in entries:
            pattern = normalize_signature(entry.message)
            key = (entry.service, pattern)
            groups[key].append(entry)

        failure_groups = []
        filtered_count = 0

        for (service, pattern), group_entries in groups.items():
            if self.retry_detector.is_retry_loop(group_entries):
                filtered_count += len(group_entries)
                continue

            if log_start_time:
                all_startup = all(
                    self.startup_detector.is_startup_error(e, log_start_time)
                    for e in group_entries if e.timestamp
                )
                if all_startup and len(group_entries) < 10:
                    filtered_count += len(group_entries)
                    continue

            failure_groups.append(self._build_group(service, pattern, group_entries))

        print(f"Filtered {filtered_count} retry/startup errors")
        failure_groups.sort(key=lambda g: g.occurrences, reverse=True)

        return failure_groups

    def _build_group(self, service: str, pattern: str,
                    entries: List[LogEntry]) -> FailureGroup:
        """Build a failure group with full context."""
        sorted_entries = self._sort_by_timestamp(entries)
        time_start, time_end = self._get_time_window(sorted_entries)

        return FailureGroup(
            id=f"FG{hash(service + pattern) % 10000:04d}",
            service=service,
            error_pattern=match_error_pattern(entries[0].message),
            time_window_start=time_start,
            time_window_end=time_end,
            occurrences=len(entries),
            category=entries[0].category,
            all_occurrences=sorted_entries,
            sample_with_context=self._extract_samples(sorted_entries),
            code_locations=self._collect_code_locations(entries)[:10],
        )

    @staticmethod
    def _sort_by_timestamp(entries: List[LogEntry]) -> List[LogEntry]:
        """Return entries sorted by timestamp, falling back to original order."""
        timestamped = sorted(
            [e for e in entries if e.timestamp],
            key=lambda e: e.timestamp,
        )
        return timestamped if timestamped else entries

    @staticmethod
    def _get_time_window(sorted_entries: List[LogEntry]) -> Tuple[datetime, datetime]:
        """Derive time window from sorted entries."""
        if sorted_entries and sorted_entries[0].timestamp:
            return sorted_entries[0].timestamp, sorted_entries[-1].timestamp
        now = datetime.now()
        return now, now

    @staticmethod
    def _collect_code_locations(entries: List[LogEntry]) -> List[Dict]:
        """Collect unique source code locations from entries."""
        seen = set()
        locations = []
        for entry in entries:
            if entry.source_file and entry.source_line:
                key = (entry.source_file, entry.source_line)
                if key not in seen:
                    seen.add(key)
                    locations.append({
                        'file': entry.source_file,
                        'line': entry.source_line,
                        'context': entry.message[:100],
                    })
        return locations

    def _extract_samples(self, sorted_entries: List[LogEntry]) -> List[ErrorContext]:
        """Extract context samples from first, middle, and last entries."""
        if not self.context_extractor or not self.debug_dir:
            return []

        sample_indices = [0]
        if len(sorted_entries) > 2:
            sample_indices.append(len(sorted_entries) // 2)
        if len(sorted_entries) > 1:
            sample_indices.append(-1)

        return [
            self.context_extractor.extract_context(sorted_entries[idx], self.debug_dir)
            for idx in sample_indices[:5]
        ]


# ---------------------------------------------------------------------------
# Main Analyzer
# ---------------------------------------------------------------------------

class LogAnalyzer:
    """Parse logs, filter noise, group real failures with context."""

    def __init__(self, debug_dir: str):
        self.debug_dir = Path(debug_dir)
        self.logs_dir = self.debug_dir / "logs"

        self.all_entries: List[LogEntry] = []
        self.error_entries: List[LogEntry] = []
        self.failure_groups: List[FailureGroup] = []

        self.log_start_time: Optional[datetime] = None
        self.log_end_time: Optional[datetime] = None

        self.grouper = FailureGrouper(debug_dir=self.debug_dir)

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

                        if entry.timestamp:
                            self._update_time_range(entry.timestamp)
        except Exception as e:
            print(f"Warning: error parsing {file_path}: {e}")

    def _update_time_range(self, timestamp: datetime) -> None:
        """Expand the tracked time range to include the given timestamp."""
        if self.log_start_time is None or timestamp < self.log_start_time:
            self.log_start_time = timestamp
        if self.log_end_time is None or timestamp > self.log_end_time:
            self.log_end_time = timestamp

    def filter_errors(self) -> None:
        """Filter for real errors."""
        print("Filtering for real errors...\n")

        for entry in self.all_entries:
            if is_basic_noise(entry):
                continue

            if is_real_error(entry):
                self.error_entries.append(entry)

        print(f"Found {len(self.error_entries)} error entries (before retry filtering)")

    def group_failures(self) -> None:
        """Group failures by time window and component."""
        print("Grouping failures and extracting context...\n")

        self.failure_groups = self.grouper.group_failures(
            self.error_entries,
            self.log_start_time
        )

        print(f"Created {len(self.failure_groups)} failure groups\n")

    def generate_report(self) -> Dict:
        """Generate detailed failure report."""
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
            'failure_groups': [group.to_dict() for group in self.failure_groups]
        }

    def print_summary(self) -> None:
        """Print summary of findings."""
        print("\n" + "=" * 100)
        print("FAILURE ANALYSIS - Intelligent Log Analysis")
        print("=" * 100)

        report = self.generate_report()
        summary = report['summary']

        print(f"\nSummary:")
        print(f"  Total logs parsed: {summary['total_logs']:,}")
        print(f"  Error entries found: {summary['error_entries']:,}")
        print(f"  Real failure groups: {summary['failure_groups']}")

        if self.failure_groups:
            print(f"\nTop Failure Groups:\n")

            for i, group in enumerate(self.failure_groups[:10], 1):
                duration = int((group.time_window_end - group.time_window_start).total_seconds() / 60)

                print(f"{i}. [{group.id}] {group.service} - {group.error_pattern}")
                print(f"   Occurrences: {group.occurrences}")
                print(f"   Duration: {duration} min")
                print(f"   Timestamps: {len(group.all_occurrences)} tracked")
                print(f"   Context samples: {len(group.sample_with_context)}")

                if group.code_locations:
                    print(f"   Code: {group.code_locations[0]['file']}:{group.code_locations[0]['line']}")

                print()

        print("=" * 100)

    @staticmethod
    def _extract_service_name(file_path: str) -> str:
        """Extract service name from log file path."""
        parts = Path(file_path).parts

        if 'k8_infra' in parts:
            idx = parts.index('k8_infra')
            if idx + 2 < len(parts):
                return parts[idx + 2]

        name = Path(file_path).stem

        for suffix in ['-diag', '.log', '-controller']:
            name = name.replace(suffix, '')

        return name


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------

def main() -> None:
    debug_dir = sys.argv[1] if len(sys.argv) > 1 else "/Users/nmudivar/Projects/work/debug"

    print(f"\nLog Parser v6 - Intelligent Log Analysis")
    print(f"Debug directory: {debug_dir}\n")

    analyzer = LogAnalyzer(debug_dir)
    analyzer.parse_all_logs()
    analyzer.filter_errors()
    analyzer.group_failures()
    analyzer.print_summary()

    # Save report
    report = analyzer.generate_report()
    output_file = Path(debug_dir) / "data" / "log_analysis_v6.json"
    output_file.parent.mkdir(exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump(report, f, indent=2)

    print(f"\nDetailed report with context: {output_file}\n")


if __name__ == "__main__":
    main()
