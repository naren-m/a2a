#!/usr/bin/env python3
"""
Log Parser v3 - Advanced RCA with Dependency Analysis and Cascading Failure Detection

Improvements over v2:
1. Temporal correlation analysis - detects cascading failures in time windows
2. Service dependency graph - understands which services depend on which
3. Database-specific detection - recognizes DB startup patterns
4. Primary vs Secondary failure classification
5. Root cause identification - finds the primary issue causing cascades
6. Enhanced reporting - shows root causes with cascading symptoms
"""

import re
import json
import sys
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Set, Tuple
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


class FailureType(Enum):
    PRIMARY = "root_cause"          # The actual problem
    SECONDARY = "cascading_symptom" # Caused by primary failure
    INDEPENDENT = "unrelated"       # Separate issue
    STARTUP_TRANSIENT = "startup"   # Expected during startup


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

    # New fields for RCA
    failure_type: FailureType = FailureType.INDEPENDENT
    caused_by: Optional[str] = None  # ID of primary failure causing this
    causes: List[str] = field(default_factory=list)  # IDs of failures this causes
    dependency_on: List[str] = field(default_factory=list)  # Services this depends on


@dataclass
class RootCause:
    """Represents an identified root cause with its cascading effects."""
    primary_failure: FailureCluster
    cascading_failures: List[FailureCluster]
    time_window: Tuple[datetime, datetime]
    affected_services: Set[str]
    total_symptom_count: int
    confidence: float  # 0.0 to 1.0


# ---------------------------------------------------------------------------
# Service Dependency Graph
# ---------------------------------------------------------------------------

# Service dependency mappings (what depends on what)
SERVICE_DEPENDENCIES = {
    # Application services
    "falcon": ["cockroachdb", "infra-postgres", "config-service", "k8-api-server"],
    "helios": ["cockroachdb", "infra-postgres"],
    "magellan": ["cockroachdb", "infra-postgres"],
    "cdg-manager": ["cockroachdb", "infra-postgres"],

    # Config and state services
    "config-service": ["cockroachdb", "infra-postgres"],
    "topo-svc": ["cockroachdb", "infra-postgres"],

    # K8s components
    "k8-api-server": ["etcd", "cockroachdb", "infra-postgres"],
    "kubelet": ["k8-api-server"],
    "admission": ["k8-api-server", "cockroachdb"],
    "admission-controller": ["k8-api-server", "cockroachdb"],

    # Infrastructure
    "sp-controller": ["cockroachdb", "infra-postgres", "k8-api-server"],
    "release-controller": ["cockroachdb", "infra-postgres"],
    "firmware-controller": ["cockroachdb", "infra-postgres"],

    # API and messaging
    "apigwmgr": ["cockroachdb", "infra-postgres"],
    "tyk": ["redis", "cockroachdb"],
    "nats": [],

    # Data stores (no dependencies - they are the foundation)
    "cockroachdb": [],
    "infra-postgres": [],
    "etcd": [],
    "redis": [],
}

# Normalize service names (handle variations in log file names)
SERVICE_NAME_MAPPINGS = {
    "kube-apiserver": "k8-api-server",
    "k8": "k8-api-server",
    "kubese-admission": "admission-controller",
    "postgres": "infra-postgres",
    "pg-timeseries-db": "infra-postgres",
    "crdb": "cockroachdb",
}


def normalize_service_name(service: str) -> str:
    """Normalize service names to canonical form."""
    service_lower = service.lower().strip()

    # Check direct mappings
    if service_lower in SERVICE_NAME_MAPPINGS:
        return SERVICE_NAME_MAPPINGS[service_lower]

    # Check if it's a known service
    if service_lower in SERVICE_DEPENDENCIES:
        return service_lower

    # Extract base name from log file paths
    for pattern in ["-diag", "-controller", ".log", "-svc"]:
        if pattern in service_lower:
            service_lower = service_lower.replace(pattern, "")

    return service_lower


def get_dependencies(service: str) -> List[str]:
    """Get list of services that the given service depends on."""
    normalized = normalize_service_name(service)
    return SERVICE_DEPENDENCIES.get(normalized, [])


def is_infrastructure_service(service: str) -> bool:
    """Check if a service is infrastructure (database, storage, etc.)."""
    normalized = normalize_service_name(service)
    return normalized in ["cockroachdb", "infra-postgres", "etcd", "redis", "nats"]


# ---------------------------------------------------------------------------
# Database Detection Patterns
# ---------------------------------------------------------------------------

DB_STARTUP_INDICATORS = [
    re.compile(r'waiting for database', re.IGNORECASE),
    re.compile(r'connection refused.*:26257'),  # CockroachDB port
    re.compile(r'connection refused.*:5432'),   # Postgres port
    re.compile(r'dial tcp.*26257.*connection refused'),
    re.compile(r'dial tcp.*5432.*connection refused'),
    re.compile(r'failed to connect to database', re.IGNORECASE),
    re.compile(r'database.*not (ready|available)', re.IGNORECASE),
    re.compile(r'unable to.*database', re.IGNORECASE),
    re.compile(r'(postgres|cockroach).*not.*ready', re.IGNORECASE),
]

DB_CONNECTION_PATTERNS = [
    re.compile(r'connection.*database', re.IGNORECASE),
    re.compile(r'database.*connection', re.IGNORECASE),
    re.compile(r'postgres', re.IGNORECASE),
    re.compile(r'cockroach', re.IGNORECASE),
]


def is_db_connection_failure(message: str) -> bool:
    """Check if the failure is related to database connectivity."""
    return any(pattern.search(message) for pattern in DB_STARTUP_INDICATORS)


def mentions_database(message: str) -> bool:
    """Check if the message mentions database."""
    return any(pattern.search(message) for pattern in DB_CONNECTION_PATTERNS)


# ---------------------------------------------------------------------------
# Shared Constants (from v2)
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

K8S_MARKERS = ('/k8/', 'kube-', 'pods/', 'csi-')
INFRA_MARKERS = ('/k8_infra/', 'apigw', 'spm', 'redis', 'tyk', 'srms')

SEVERITY_SCORES = {'FATAL': 100, 'PANIC': 100, 'ERROR': 70, 'WARN': 40}


# ---------------------------------------------------------------------------
# Parsing Helpers (from v2)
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


def match_error_pattern(message: str) -> Optional[tuple]:
    msg = message.lower()
    for test, sig, label in ERROR_PATTERNS:
        if test(msg):
            return sig, label
    return None


def get_error_signature(entry: LogEntry) -> str:
    result = match_error_pattern(entry.message)
    if result:
        return result[0]
    words = re.findall(r'\b\w+\b', entry.message.lower())
    return '_'.join(words[:4]) if words else 'unknown'


def get_error_type(entry: LogEntry) -> str:
    result = match_error_pattern(entry.message)
    if result:
        return result[1]
    return 'Runtime Error'


def normalize_signature(message: str) -> str:
    sig = message
    for pattern, replacement in SIGNATURE_REPLACEMENTS:
        sig = pattern.sub(replacement, sig)
    return sig[:200]


# ---------------------------------------------------------------------------
# Log Context
# ---------------------------------------------------------------------------

class LogContext:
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
# Noise Filtering
# ---------------------------------------------------------------------------

def is_noise(entry: LogEntry, context: LogContext) -> bool:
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
        # Allow DB connection errors during startup to be analyzed
        # They'll be classified as STARTUP_TRANSIENT later

    if RETRY_RE.search(entry.message):
        sig = normalize_signature(entry.message)
        if context.get_error_count(sig) > 5:
            return True

    return False


def is_real_failure(entry: LogEntry, context: LogContext) -> bool:
    msg_lower = entry.message.lower()

    if entry.level in ('FATAL', 'PANIC'):
        return any(indicator in msg_lower for indicator in FATAL_INDICATORS)

    if entry.level == 'ERROR':
        # Don't filter out startup DB connection errors - we want to analyze them
        return any(indicator in msg_lower for indicator in ERROR_INDICATORS)

    return False


# ---------------------------------------------------------------------------
# Failure Clustering (Enhanced)
# ---------------------------------------------------------------------------

class FailureClusterer:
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

        service = normalize_service_name(entries[0].service)
        deps = get_dependencies(service)

        return FailureCluster(
            id=f"F{hash(signature + service) % 1000:03d}",
            severity=severity,
            service=service,
            error_type=get_error_type(entries[0]),
            first_seen=entries_sorted[0].timestamp or datetime.now(),
            last_seen=entries_sorted[-1].timestamp or datetime.now(),
            occurrences=len(entries),
            sample_logs=entries[:3],
            error_pattern=signature,
            category=entries[0].category,
            code_hints=code_hints[:5],
            dependency_on=deps,
        )


# ---------------------------------------------------------------------------
# Root Cause Analysis Engine
# ---------------------------------------------------------------------------

class RootCauseAnalyzer:
    """Identifies primary failures and their cascading effects."""

    def __init__(self, cascade_window_minutes: int = 30):
        self.cascade_window = timedelta(minutes=cascade_window_minutes)

    def analyze(self, clusters: List[FailureCluster],
                context: LogContext) -> List[RootCause]:
        """
        Identify root causes and classify all failures.

        Steps:
        1. Detect potential database startup issues
        2. Find temporal correlation windows (high failure density)
        3. Build dependency graph for failures
        4. Classify each failure as PRIMARY, SECONDARY, or INDEPENDENT
        5. Generate root cause reports
        """
        if not clusters:
            return []

        # Step 1: Detect database availability issues
        db_related_failures, db_root_cause = self._detect_database_issues(clusters, context)

        # If we inferred a database root cause, add it to the clusters
        if db_root_cause and db_root_cause.id == "DB_INFERRED":
            clusters.insert(0, db_root_cause)

        # Step 2: Find time windows with high failure density
        cascade_windows = self._find_cascade_windows(clusters)

        # Step 3: Classify failures
        self._classify_failures(clusters, db_related_failures, cascade_windows, db_root_cause)

        # Step 4: Generate root cause reports
        root_causes = self._generate_root_causes(clusters)

        return root_causes

    def _detect_database_issues(self, clusters: List[FailureCluster],
                                 context: LogContext) -> Tuple[List[FailureCluster], Optional[FailureCluster]]:
        """Detect if database was unavailable/slow to start."""
        db_related = []
        explicit_db_failure = None

        for cluster in clusters:
            # Check if it's a database service having issues
            if is_infrastructure_service(cluster.service):
                if cluster.service in ['cockroachdb', 'infra-postgres']:
                    cluster.failure_type = FailureType.PRIMARY
                    cluster.severity = 100  # Critical infrastructure
                    explicit_db_failure = cluster
                    db_related.append(cluster)
                    continue

            # Check if failures mention database connectivity
            for log in cluster.sample_logs:
                if is_db_connection_failure(log.message):
                    cluster.failure_type = FailureType.SECONDARY
                    cluster.caused_by = "DB_INFERRED"
                    db_related.append(cluster)
                    break

        # If we have DB connection failures but no explicit DB service failure,
        # create an inferred root cause
        inferred_db_failure = None
        if db_related and not explicit_db_failure:
            # Find the time window of all DB connection failures
            first_failure = min(c.first_seen for c in db_related)
            last_failure = max(c.last_seen for c in db_related)

            # Create synthetic primary failure for database
            inferred_db_failure = FailureCluster(
                id="DB_INFERRED",
                severity=100,
                service="infra-postgres",
                error_type="Database Startup Delay",
                first_seen=first_failure,
                last_seen=last_failure,
                occurrences=sum(c.occurrences for c in db_related),
                sample_logs=[],
                error_pattern="inferred_database_unavailable",
                category=LogCategory.INFRA,
                failure_type=FailureType.PRIMARY,
            )

        return db_related, inferred_db_failure or explicit_db_failure

    def _find_cascade_windows(self, clusters: List[FailureCluster]) -> List[Tuple[datetime, datetime]]:
        """Find time windows with high failure density."""
        if not clusters:
            return []

        # Get all failure timestamps
        timestamps = []
        for cluster in clusters:
            timestamps.append(cluster.first_seen)
            timestamps.append(cluster.last_seen)

        timestamps.sort()

        # Find windows with high density
        windows = []
        window_size = timedelta(minutes=5)

        for i, ts in enumerate(timestamps[:-1]):
            window_end = ts + self.cascade_window
            failures_in_window = sum(
                1 for c in clusters
                if c.first_seen <= window_end and c.last_seen >= ts
            )

            # If >10 failures in 30min window, it's likely a cascade
            if failures_in_window >= 10:
                windows.append((ts, window_end))

        # Merge overlapping windows
        if windows:
            merged = [windows[0]]
            for start, end in windows[1:]:
                if start <= merged[-1][1]:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], end))
                else:
                    merged.append((start, end))
            return merged

        return windows

    def _classify_failures(self, clusters: List[FailureCluster],
                           db_issues: List[FailureCluster],
                           cascade_windows: List[Tuple[datetime, datetime]],
                           db_root_cause: Optional[FailureCluster] = None) -> None:
        """Classify each failure as PRIMARY, SECONDARY, or INDEPENDENT."""

        for cluster in clusters:
            # Skip the inferred database root cause itself
            if cluster.id == "DB_INFERRED":
                continue

            # Already classified as database-related
            if cluster.failure_type != FailureType.INDEPENDENT:
                # Link to the root cause if we have one
                if db_root_cause and cluster.caused_by == "DB_INFERRED":
                    cluster.caused_by = db_root_cause.id
                    db_root_cause.causes.append(cluster.id)
                continue

            # Check if it's an infrastructure service (likely primary)
            if is_infrastructure_service(cluster.service):
                cluster.failure_type = FailureType.PRIMARY
                continue

            # Check if it depends on a failed service
            for dep in cluster.dependency_on:
                # Check if any DB issues overlap with this failure
                if db_root_cause and dep in ['cockroachdb', 'infra-postgres']:
                    if self._failures_overlap(cluster, db_root_cause):
                        cluster.failure_type = FailureType.SECONDARY
                        cluster.caused_by = db_root_cause.id
                        db_root_cause.causes.append(cluster.id)
                        break

                for db_cluster in db_issues:
                    if (dep in ['cockroachdb', 'infra-postgres'] and
                        self._failures_overlap(cluster, db_cluster)):
                        cluster.failure_type = FailureType.SECONDARY
                        cluster.caused_by = db_cluster.id
                        db_cluster.causes.append(cluster.id)
                        break

                if cluster.failure_type == FailureType.SECONDARY:
                    break

            # Check if it's in a cascade window
            if cluster.failure_type == FailureType.INDEPENDENT:
                for window_start, window_end in cascade_windows:
                    if (cluster.first_seen >= window_start and
                        cluster.first_seen <= window_end):
                        # Check if it's a startup phase issue
                        if (window_end - window_start) < timedelta(minutes=30):
                            cluster.failure_type = FailureType.STARTUP_TRANSIENT
                        else:
                            cluster.failure_type = FailureType.SECONDARY
                            # Link to DB root cause if in the window
                            if db_root_cause:
                                cluster.caused_by = db_root_cause.id
                                db_root_cause.causes.append(cluster.id)
                        break

    def _failures_overlap(self, f1: FailureCluster, f2: FailureCluster) -> bool:
        """Check if two failure time windows overlap."""
        return not (f1.last_seen < f2.first_seen or f2.last_seen < f1.first_seen)

    def _generate_root_causes(self, clusters: List[FailureCluster]) -> List[RootCause]:
        """Generate root cause reports from classified failures."""
        root_causes = []

        # Find all primary failures
        primary_failures = [c for c in clusters if c.failure_type == FailureType.PRIMARY]

        for primary in primary_failures:
            # Find all cascading failures caused by this primary
            cascading = [
                c for c in clusters
                if c.caused_by == primary.id or primary.id in [c.caused_by]
            ]

            if not cascading and not is_infrastructure_service(primary.service):
                # Not a real root cause if it didn't cause anything
                continue

            # Calculate time window
            all_failures = [primary] + cascading
            time_window = (
                min(f.first_seen for f in all_failures),
                max(f.last_seen for f in all_failures)
            )

            # Collect affected services
            affected_services = set(f.service for f in all_failures)

            # Calculate total symptom count
            total_symptoms = sum(f.occurrences for f in cascading)

            # Calculate confidence score
            confidence = self._calculate_confidence(primary, cascading, time_window)

            root_causes.append(RootCause(
                primary_failure=primary,
                cascading_failures=cascading,
                time_window=time_window,
                affected_services=affected_services,
                total_symptom_count=total_symptoms,
                confidence=confidence
            ))

        # Sort by impact (total symptoms + affected services)
        root_causes.sort(
            key=lambda rc: (rc.total_symptom_count, len(rc.affected_services)),
            reverse=True
        )

        return root_causes

    def _calculate_confidence(self, primary: FailureCluster,
                              cascading: List[FailureCluster],
                              time_window: Tuple[datetime, datetime]) -> float:
        """Calculate confidence score for root cause identification."""
        score = 0.0

        # Infrastructure service failure = high confidence
        if is_infrastructure_service(primary.service):
            score += 0.4

        # Many cascading failures = high confidence
        if len(cascading) > 10:
            score += 0.3
        elif len(cascading) > 5:
            score += 0.2
        elif len(cascading) > 0:
            score += 0.1

        # Tight time window = high confidence
        window_duration = (time_window[1] - time_window[0]).total_seconds() / 60
        if window_duration < 30:
            score += 0.2
        elif window_duration < 60:
            score += 0.1

        # Dependency relationships = high confidence
        cascading_depend_on_primary = sum(
            1 for c in cascading
            if primary.service in c.dependency_on
        )
        if cascading_depend_on_primary > 0:
            score += 0.2

        return min(1.0, score)


# ---------------------------------------------------------------------------
# Main Orchestrator (Enhanced)
# ---------------------------------------------------------------------------

class LogAnalyzer:
    def __init__(self, debug_dir: str):
        self.debug_dir = Path(debug_dir)
        self.logs_dir = self.debug_dir / "logs"
        self.context = LogContext()
        self.clusterer = FailureClusterer()
        self.rca_analyzer = RootCauseAnalyzer()

        self.categorized_logs: Dict[LogCategory, List[LogEntry]] = {
            cat: [] for cat in LogCategory
        }
        self.failures: List[LogEntry] = []
        self.failure_clusters: List[FailureCluster] = []
        self.root_causes: List[RootCause] = []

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

    def detect_failures(self) -> None:
        print("\nDetecting real failures...\n")

        for entry in self.context.entries:
            if is_noise(entry, self.context):
                continue
            if is_real_failure(entry, self.context):
                self.failures.append(entry)

        print(f"Found {len(self.failures)} real failures")

        self.failure_clusters = self.clusterer.cluster(self.failures)
        print(f"Clustered into {len(self.failure_clusters)} groups")

    def perform_rca(self) -> None:
        """Perform root cause analysis."""
        print("\nPerforming root cause analysis...\n")

        self.root_causes = self.rca_analyzer.analyze(
            self.failure_clusters,
            self.context
        )

        print(f"Identified {len(self.root_causes)} root causes")

        # Count failure types
        type_counts = defaultdict(int)
        for cluster in self.failure_clusters:
            type_counts[cluster.failure_type] += 1

        print(f"  Primary failures: {type_counts[FailureType.PRIMARY]}")
        print(f"  Cascading symptoms: {type_counts[FailureType.SECONDARY]}")
        print(f"  Startup transients: {type_counts[FailureType.STARTUP_TRANSIENT]}")
        print(f"  Independent issues: {type_counts[FailureType.INDEPENDENT]}\n")

    def generate_report(self) -> Dict:
        """Generate comprehensive report with RCA."""

        # Classify clusters by type
        primary_failures = [c for c in self.failure_clusters
                           if c.failure_type == FailureType.PRIMARY]
        cascading_failures = [c for c in self.failure_clusters
                             if c.failure_type == FailureType.SECONDARY]
        startup_failures = [c for c in self.failure_clusters
                           if c.failure_type == FailureType.STARTUP_TRANSIENT]
        independent_failures = [c for c in self.failure_clusters
                               if c.failure_type == FailureType.INDEPENDENT]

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
                'root_causes_identified': len(self.root_causes),
            },
            'root_causes': [
                {
                    'primary_failure': cluster_to_dict(rc.primary_failure),
                    'cascading_count': len(rc.cascading_failures),
                    'total_symptom_occurrences': rc.total_symptom_count,
                    'affected_services': sorted(rc.affected_services),
                    'time_window': {
                        'start': rc.time_window[0].isoformat(),
                        'end': rc.time_window[1].isoformat(),
                        'duration_minutes': int((rc.time_window[1] - rc.time_window[0]).total_seconds() / 60),
                    },
                    'confidence': rc.confidence,
                    'cascading_failures': [
                        cluster_to_dict(c, include_timing=False)
                        for c in rc.cascading_failures[:10]
                    ],
                }
                for rc in self.root_causes
            ],
            'failure_classification': {
                'primary': [cluster_to_dict(c) for c in primary_failures],
                'cascading': [cluster_to_dict(c, include_timing=False)
                             for c in cascading_failures[:20]],
                'startup_transient': [cluster_to_dict(c, include_timing=False)
                                     for c in startup_failures[:10]],
                'independent': [cluster_to_dict(c) for c in independent_failures[:10]],
            },
            'legacy_critical_failures': [
                cluster_to_dict(c) for c in self.failure_clusters[:10]
                if c.severity >= 70
            ],
        }

    def print_summary(self) -> None:
        """Print enhanced summary with RCA insights."""
        print("\n" + "=" * 100)
        print("LOG ANALYSIS SUMMARY WITH ROOT CAUSE ANALYSIS")
        print("=" * 100)

        report = self.generate_report()
        summary = report['summary']

        print(f"\nOverview:")
        print(f"   Total logs: {summary['total_logs']:,}")
        print(f"   Real failures: {summary['failures_detected']:,}")
        print(f"   Failure clusters: {summary['failure_clusters']}")
        print(f"   Root causes identified: {summary['root_causes_identified']}")

        # Print root causes
        if report['root_causes']:
            print("\n" + "=" * 100)
            print("ROOT CAUSE ANALYSIS")
            print("=" * 100)

            for i, rc in enumerate(report['root_causes'], 1):
                primary = rc['primary_failure']
                print(f"\n{i}. PRIMARY FAILURE: {primary['service']} - {primary['error_type']}")
                print(f"   Status: {primary.get('failure_type', 'PRIMARY').upper()}")
                print(f"   Confidence: {rc['confidence']:.0%}")
                print(f"   Time Window: {rc['time_window']['start']} to {rc['time_window']['end']}")
                print(f"   Duration: {rc['time_window']['duration_minutes']} minutes")
                print(f"   \n   Issue: {primary['sample_messages'][0] if primary.get('sample_messages') else 'N/A'}")
                print(f"\n   CASCADING IMPACT:")
                print(f"   - Cascading failures: {rc['cascading_count']}")
                print(f"   - Total symptom occurrences: {rc['total_symptom_occurrences']}")
                print(f"   - Affected services: {', '.join(rc['affected_services'])}")

                if rc['cascading_failures']:
                    print(f"\n   Top Cascading Symptoms:")
                    for cf in rc['cascading_failures'][:5]:
                        print(f"   - [{cf['id']}] {cf['service']}: {cf['error_type']} ({cf['occurrences']}x)")

                print("\n   " + "-" * 96)

        print("\n" + "=" * 100)

def cluster_to_dict(cluster: FailureCluster, *, include_timing: bool = True) -> Dict:
    """Convert a FailureCluster to a JSON-serializable dict."""
    result = {
        'id': cluster.id,
        'severity': cluster.severity,
        'service': cluster.service,
        'category': cluster.category.value,
        'error_type': cluster.error_type,
        'occurrences': cluster.occurrences,
        'failure_type': cluster.failure_type.value,
    }
    if cluster.caused_by:
        result['caused_by'] = cluster.caused_by
    if cluster.causes:
        result['causes'] = cluster.causes
    if include_timing:
        result['first_seen'] = cluster.first_seen.isoformat()
        result['last_seen'] = cluster.last_seen.isoformat()
        result['error_pattern'] = cluster.error_pattern
        result['sample_messages'] = [e.message[:150] for e in cluster.sample_logs]
    result['code_hints'] = cluster.code_hints
    result['dependencies'] = cluster.dependency_on
    return result


def _extract_service_name(file_path: str) -> str:
    """Extract service name from the log file path."""
    parts = Path(file_path).parts
    if 'k8_infra' in parts:
        idx = parts.index('k8_infra')
        if idx + 2 < len(parts):
            return parts[idx + 2]

    # Get the file name without extension
    name = Path(file_path).stem

    # Clean up common suffixes
    for suffix in ['-diag', '.log', '-controller']:
        name = name.replace(suffix, '')

    return name


def main() -> None:
    debug_dir = sys.argv[1] if len(sys.argv) > 1 else "/Users/nmudivar/Projects/work/debug"

    print(f"\nLog Parser v3 - Advanced Root Cause Analysis")
    print(f"Debug directory: {debug_dir}\n")

    analyzer = LogAnalyzer(debug_dir)
    analyzer.parse_all_logs()
    analyzer.detect_failures()
    analyzer.perform_rca()
    analyzer.print_summary()

    report = analyzer.generate_report()
    output_file = Path(debug_dir) / "data" / "log_analysis_v3_rca.json"
    output_file.parent.mkdir(exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump(report, f, indent=2)

    print(f"\nDetailed RCA report: {output_file}\n")


if __name__ == "__main__":
    main()
