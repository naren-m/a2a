#!/usr/bin/env python3
"""
Simple MVP Log Parser for RCA Agent
Categorizes logs and identifies real failures
"""

import re
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from collections import defaultdict
from dataclasses import dataclass, asdict
from enum import Enum


class LogCategory(Enum):
    """Log categorization"""
    K8S = "kubernetes"
    INFRA = "infrastructure"
    APP = "application"
    UNKNOWN = "unknown"


class LogLevel(Enum):
    """Log severity levels"""
    FATAL = 100
    PANIC = 100
    ERROR = 70
    WARN = 40
    INFO = 20
    DEBUG = 10


@dataclass
class LogEntry:
    """Structured log entry"""
    timestamp: Optional[datetime]
    level: str
    message: str
    service: str
    file_path: str
    category: LogCategory
    raw_line: str
    metadata: Dict = None

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class FailureCluster:
    """Group of related failures"""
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


class LogCategorizer:
    """Categorize logs into K8s, Infrastructure, or Application"""

    K8S_PATTERNS = [
        r'/k8/',
        r'kube-',
        r'k8s',
        r'kubernetes',
        r'pods/',
        r'csi-',
        r'kubese-',
    ]

    INFRA_PATTERNS = [
        r'/k8_infra/',
        r'apigw',
        r'spm',
        r'redis',
        r'tyk',
        r'srms',
        r'bifrost',
        r'etcd',
    ]

    APP_PATTERNS = [
        r'falcon',
        r'keyhole',
        r'kms',
        r'loghandler',
        r'storaged',
    ]

    @classmethod
    def categorize(cls, file_path: str) -> LogCategory:
        """Determine log category from file path"""
        path_lower = file_path.lower()

        # Check K8s patterns
        if any(re.search(pattern, path_lower) for pattern in cls.K8S_PATTERNS):
            return LogCategory.K8S

        # Check Infrastructure patterns
        if any(re.search(pattern, path_lower) for pattern in cls.INFRA_PATTERNS):
            return LogCategory.INFRA

        # Check Application patterns
        if any(re.search(pattern, path_lower) for pattern in cls.APP_PATTERNS):
            return LogCategory.APP

        return LogCategory.UNKNOWN


class LogParser:
    """Parse various log formats"""

    # JSON log pattern (like apigwmgr.log)
    JSON_PATTERN = re.compile(r'^\{.*\}$')

    # Standard log pattern with timestamp
    STANDARD_PATTERN = re.compile(
        r'^(?P<timestamp>\d{4}/\d{2}/\d{2}\s+\d{2}:\d{2}:\d{2})'
        r'\s+\[(?P<level>\w+)\]'
        r'\s+(?P<message>.+)$'
    )

    # ISO timestamp pattern
    ISO_PATTERN = re.compile(
        r'^(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[.\d]*Z?)'
    )

    @staticmethod
    def parse_timestamp(ts_str: str) -> Optional[datetime]:
        """Parse various timestamp formats"""
        formats = [
            '%Y/%m/%d %H:%M:%S',
            '%Y-%m-%dT%H:%M:%S.%fZ',
            '%Y-%m-%dT%H:%M:%SZ',
            '%Y-%m-%dT%H:%M:%S',
        ]

        for fmt in formats:
            try:
                return datetime.strptime(ts_str.split('.')[0] if '.' in ts_str else ts_str,
                                       fmt.replace('.%f', ''))
            except ValueError:
                continue
        return None

    @staticmethod
    def extract_level(line: str, data: Dict = None) -> str:
        """Extract log level from line or JSON data"""
        if data and 'level' in data:
            return data['level'].upper()

        # Check for level indicators in line
        level_patterns = [
            (r'\[FATAL\]|\bFATAL\b', 'FATAL'),
            (r'\[PANIC\]|\bPANIC\b', 'PANIC'),
            (r'\[ERR\]|\[ERROR\]|\bERROR\b', 'ERROR'),
            (r'\[WARN\]|\bWARN\b', 'WARN'),
            (r'\[INFO\]|\bINFO\b', 'INFO'),
            (r'\[DEBUG\]|\bDEBUG\b', 'DEBUG'),
        ]

        for pattern, level in level_patterns:
            if re.search(pattern, line, re.IGNORECASE):
                return level

        return 'INFO'  # Default

    @classmethod
    def parse_line(cls, line: str, file_path: str, service: str,
                   category: LogCategory) -> Optional[LogEntry]:
        """Parse a single log line"""
        line = line.strip()
        if not line:
            return None

        timestamp = None
        level = 'INFO'
        message = line
        metadata = {}

        # Try JSON format
        if cls.JSON_PATTERN.match(line):
            try:
                data = json.loads(line)
                timestamp = cls.parse_timestamp(data.get('time', ''))
                level = cls.extract_level(line, data)
                message = data.get('message', line)
                metadata = {k: v for k, v in data.items()
                          if k not in ['time', 'level', 'message']}
            except json.JSONDecodeError:
                pass

        # Try standard format
        else:
            match = cls.STANDARD_PATTERN.match(line)
            if match:
                timestamp = cls.parse_timestamp(match.group('timestamp'))
                level = match.group('level').upper()
                message = match.group('message')
            else:
                # Try to extract timestamp from beginning
                iso_match = cls.ISO_PATTERN.match(line)
                if iso_match:
                    timestamp = cls.parse_timestamp(iso_match.group('timestamp'))
                    message = line[iso_match.end():].strip()

                level = cls.extract_level(line)

        return LogEntry(
            timestamp=timestamp,
            level=level,
            message=message,
            service=service,
            file_path=file_path,
            category=category,
            raw_line=line,
            metadata=metadata
        )


class NoiseFilter:
    """Filter out benign/noisy log patterns"""

    NOISE_PATTERNS = [
        # Reconcile loops
        (r'retrying in \d+s \(\d+ left\)', 'retry_loop'),

        # Startup connection errors
        (r'dial tcp.*connect: connection refused', 'startup_connection'),

        # Controller runtime spam
        (r'controller-runtime.*was never called', 'controller_spam'),

        # Debug messages (unless they contain error indicators)
        (r'^\[DEBUG\](?!.*(error|fail|exception))', 'debug_noise'),
    ]

    @classmethod
    def is_noise(cls, entry: LogEntry, context: 'LogContext') -> bool:
        """Determine if log entry is noise"""

        # During startup window, be more tolerant
        if context.is_startup_phase(entry):
            if entry.level in ['DEBUG', 'INFO']:
                return True
            if any(pattern in entry.message.lower()
                   for pattern in ['connection refused', 'retrying']):
                return True

        # Check noise patterns
        for pattern, _ in cls.NOISE_PATTERNS:
            if re.search(pattern, entry.raw_line, re.IGNORECASE):
                return True

        return False


class LogContext:
    """Maintain context across log entries"""

    def __init__(self, startup_window_minutes: int = 10):
        self.entries: List[LogEntry] = []
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None
        self.startup_window = timedelta(minutes=startup_window_minutes)
        self.error_signatures: Dict[str, List[LogEntry]] = defaultdict(list)

    def add_entry(self, entry: LogEntry):
        """Add log entry to context"""
        if entry.timestamp:
            if not self.start_time or entry.timestamp < self.start_time:
                self.start_time = entry.timestamp
            if not self.end_time or entry.timestamp > self.end_time:
                self.end_time = entry.timestamp

        self.entries.append(entry)

        # Track error signatures
        if entry.level in ['ERROR', 'FATAL', 'PANIC']:
            sig = self._extract_signature(entry.message)
            self.error_signatures[sig].append(entry)

    @staticmethod
    def _extract_signature(message: str) -> str:
        """Extract error signature (pattern without variable parts)"""
        # Remove timestamps, IPs, ports, IDs
        sig = re.sub(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[.\d]*Z?', '<TIMESTAMP>', message)
        sig = re.sub(r'\d+\.\d+\.\d+\.\d+', '<IP>', sig)
        sig = re.sub(r':\d+', ':<PORT>', sig)
        sig = re.sub(r'[0-9a-f]{8,}', '<ID>', sig)
        return sig[:200]  # Limit length

    def is_startup_phase(self, entry: LogEntry) -> bool:
        """Check if entry is during startup phase"""
        if not self.start_time or not entry.timestamp:
            return False
        return entry.timestamp - self.start_time < self.startup_window

    def get_error_count(self, signature: str) -> int:
        """Get count of errors with same signature"""
        return len(self.error_signatures.get(signature, []))


class FailureDetector:
    """Detect real failures vs transient errors"""

    def __init__(self, retry_limit: int = 10):
        self.retry_limit = retry_limit

    def is_real_failure(self, entry: LogEntry, context: LogContext) -> bool:
        """Determine if log entry represents a real failure"""

        # Rule 1: FATAL/PANIC always real
        if entry.level in ['FATAL', 'PANIC']:
            return True

        # Rule 2: During startup, only severe errors
        if context.is_startup_phase(entry):
            return entry.level in ['FATAL', 'PANIC']

        # Rule 3: Check if error persists (appears many times)
        signature = context._extract_signature(entry.message)
        count = context.get_error_count(signature)
        if count > self.retry_limit:
            return True

        # Rule 4: ERROR level in steady state
        if entry.level == 'ERROR':
            # If it's a new error (first occurrence), flag it
            if count <= 2:
                return True

        return False


class FailureClusterer:
    """Cluster related failures together"""

    def __init__(self, time_window_minutes: int = 5):
        self.time_window = timedelta(minutes=time_window_minutes)

    def cluster_failures(self, failures: List[LogEntry]) -> List[FailureCluster]:
        """Group related failures into clusters"""
        clusters = []
        processed = set()

        for i, entry in enumerate(failures):
            if i in processed:
                continue

            # Start new cluster
            related = [entry]
            processed.add(i)
            signature = self._get_signature(entry)

            # Find related entries
            for j, other in enumerate(failures[i+1:], start=i+1):
                if j in processed:
                    continue

                if self._are_related(entry, other):
                    related.append(other)
                    processed.add(j)

            # Create cluster
            cluster = self._create_cluster(related, signature)
            clusters.append(cluster)

        return sorted(clusters, key=lambda c: c.severity, reverse=True)

    @staticmethod
    def _get_signature(entry: LogEntry) -> str:
        """Get error signature"""
        # Extract key error pattern
        msg = entry.message.lower()
        if 'connection refused' in msg:
            return 'connection_refused'
        elif 'failed to create' in msg:
            return 'creation_failed'
        elif 'timeout' in msg:
            return 'timeout'
        elif 'not found' in msg:
            return 'not_found'
        else:
            # Use first significant words
            words = re.findall(r'\b\w+\b', msg)
            return '_'.join(words[:3]) if words else 'unknown'

    def _are_related(self, e1: LogEntry, e2: LogEntry) -> bool:
        """Check if two entries are related"""
        # Same service
        if e1.service != e2.service:
            return False

        # Time proximity
        if e1.timestamp and e2.timestamp:
            if abs(e1.timestamp - e2.timestamp) > self.time_window:
                return False

        # Similar message pattern
        sig1 = self._get_signature(e1)
        sig2 = self._get_signature(e2)

        return sig1 == sig2

    def _create_cluster(self, entries: List[LogEntry],
                       signature: str) -> FailureCluster:
        """Create failure cluster from entries"""
        entries_sorted = sorted(entries, key=lambda e: e.timestamp or datetime.min)

        # Calculate severity
        severity = self._calculate_severity(entries)

        # Determine error type
        error_type = self._determine_error_type(entries[0])

        return FailureCluster(
            id=f"F{hash(signature) % 1000:03d}",
            severity=severity,
            service=entries[0].service,
            error_type=error_type,
            first_seen=entries_sorted[0].timestamp or datetime.now(),
            last_seen=entries_sorted[-1].timestamp or datetime.now(),
            occurrences=len(entries),
            sample_logs=entries[:5],  # Keep first 5
            error_pattern=signature,
            category=entries[0].category
        )

    @staticmethod
    def _calculate_severity(entries: List[LogEntry]) -> int:
        """Calculate cluster severity score"""
        base_scores = {
            'FATAL': 100,
            'PANIC': 100,
            'ERROR': 70,
            'WARN': 40,
            'INFO': 20,
            'DEBUG': 10,
        }

        max_level = max(entries, key=lambda e: base_scores.get(e.level, 0))
        score = base_scores.get(max_level.level, 0)

        # Increase if many occurrences
        if len(entries) > 10:
            score += 15

        return min(100, score)

    @staticmethod
    def _determine_error_type(entry: LogEntry) -> str:
        """Determine type of error"""
        msg = entry.message.lower()

        if 'connection' in msg and 'refused' in msg:
            return 'Connection Failure'
        elif 'timeout' in msg:
            return 'Timeout Error'
        elif 'not found' in msg or '404' in msg:
            return 'Resource Not Found'
        elif 'permission' in msg or 'denied' in msg:
            return 'Permission Error'
        elif 'failed to create' in msg:
            return 'Creation Failure'
        else:
            return 'General Error'


class IntelligentLogParser:
    """Main log parser orchestrator"""

    def __init__(self, debug_dir: str):
        self.debug_dir = Path(debug_dir)
        self.logs_dir = self.debug_dir / "logs"
        self.context = LogContext()
        self.noise_filter = NoiseFilter()
        self.failure_detector = FailureDetector()
        self.clusterer = FailureClusterer()

        # Results
        self.categorized_logs = {
            LogCategory.K8S: [],
            LogCategory.INFRA: [],
            LogCategory.APP: [],
            LogCategory.UNKNOWN: [],
        }
        self.failures = []
        self.failure_clusters = []

    def parse_all_logs(self):
        """Parse all log files in debug directory"""
        print(f"🔍 Scanning logs in {self.logs_dir}...\n")

        log_files = list(self.logs_dir.rglob("*.log"))
        print(f"Found {len(log_files)} log files\n")

        for log_file in log_files:
            self._parse_file(log_file)

        print(f"\n📊 Parsed {len(self.context.entries)} total log entries")
        print(f"   - K8s logs: {len(self.categorized_logs[LogCategory.K8S])}")
        print(f"   - Infrastructure logs: {len(self.categorized_logs[LogCategory.INFRA])}")
        print(f"   - Application logs: {len(self.categorized_logs[LogCategory.APP])}")
        print(f"   - Unknown: {len(self.categorized_logs[LogCategory.UNKNOWN])}")

    def _parse_file(self, file_path: Path):
        """Parse a single log file"""
        rel_path = str(file_path.relative_to(self.debug_dir))
        category = LogCategorizer.categorize(rel_path)
        service = self._extract_service_name(rel_path)

        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    entry = LogParser.parse_line(line, rel_path, service, category)
                    if entry:
                        self.categorized_logs[category].append(entry)
                        self.context.add_entry(entry)
        except Exception as e:
            print(f"⚠️  Error parsing {file_path}: {e}")

    @staticmethod
    def _extract_service_name(file_path: str) -> str:
        """Extract service name from file path"""
        # logs/k8_infra/apigw/apigwmgr/error.log -> apigwmgr
        parts = Path(file_path).parts
        if 'k8_infra' in parts:
            idx = parts.index('k8_infra')
            if idx + 2 < len(parts):
                return parts[idx + 2]
        elif 'k8' in parts:
            return 'kubernetes'

        # Use parent directory name
        return Path(file_path).parent.name

    def detect_failures(self):
        """Detect real failures from parsed logs"""
        print("\n🔎 Detecting failures...\n")

        for entry in self.context.entries:
            # Skip noise
            if self.noise_filter.is_noise(entry, self.context):
                continue

            # Check if real failure
            if self.failure_detector.is_real_failure(entry, self.context):
                self.failures.append(entry)

        print(f"Found {len(self.failures)} potential failures")

        # Cluster failures
        self.failure_clusters = self.clusterer.cluster_failures(self.failures)
        print(f"Clustered into {len(self.failure_clusters)} failure groups\n")

    def generate_report(self) -> Dict:
        """Generate comprehensive analysis report"""
        report = {
            'summary': {
                'total_logs': len(self.context.entries),
                'time_range': {
                    'start': self.context.start_time.isoformat() if self.context.start_time else None,
                    'end': self.context.end_time.isoformat() if self.context.end_time else None,
                },
                'categories': {
                    cat.value: len(logs)
                    for cat, logs in self.categorized_logs.items()
                },
                'failures_detected': len(self.failures),
                'failure_clusters': len(self.failure_clusters),
            },
            'failures_by_category': self._group_failures_by_category(),
            'critical_failures': self._get_critical_failures(),
            'failure_clusters': [self._cluster_to_dict(c) for c in self.failure_clusters[:10]],
        }

        return report

    def _group_failures_by_category(self) -> Dict:
        """Group failures by category"""
        grouped = {cat.value: [] for cat in LogCategory}

        for cluster in self.failure_clusters:
            grouped[cluster.category.value].append({
                'id': cluster.id,
                'service': cluster.service,
                'error_type': cluster.error_type,
                'occurrences': cluster.occurrences,
                'severity': cluster.severity,
            })

        return grouped

    def _get_critical_failures(self) -> List[Dict]:
        """Get most critical failures"""
        critical = [c for c in self.failure_clusters if c.severity >= 70]

        return [{
            'id': c.id,
            'severity': c.severity,
            'service': c.service,
            'category': c.category.value,
            'error_type': c.error_type,
            'occurrences': c.occurrences,
            'time_span': str(c.last_seen - c.first_seen),
            'sample_message': c.sample_logs[0].message if c.sample_logs else '',
        } for c in critical[:5]]

    @staticmethod
    def _cluster_to_dict(cluster: FailureCluster) -> Dict:
        """Convert cluster to dictionary"""
        return {
            'id': cluster.id,
            'severity': cluster.severity,
            'service': cluster.service,
            'category': cluster.category.value,
            'error_type': cluster.error_type,
            'occurrences': cluster.occurrences,
            'first_seen': cluster.first_seen.isoformat(),
            'last_seen': cluster.last_seen.isoformat(),
            'error_pattern': cluster.error_pattern,
            'sample_messages': [e.message[:200] for e in cluster.sample_logs[:3]],
        }

    def print_summary(self):
        """Print human-readable summary"""
        print("\n" + "="*80)
        print("📋 LOG ANALYSIS SUMMARY")
        print("="*80)

        report = self.generate_report()

        print(f"\n📊 Overview:")
        print(f"   Total logs processed: {report['summary']['total_logs']:,}")
        print(f"   Time range: {report['summary']['time_range']['start']} to {report['summary']['time_range']['end']}")

        print(f"\n📁 Logs by Category:")
        for cat, count in report['summary']['categories'].items():
            print(f"   {cat.capitalize()}: {count:,}")

        print(f"\n🚨 Failures Detected: {report['summary']['failures_detected']}")
        print(f"   Clustered into: {report['summary']['failure_clusters']} groups")

        if report['critical_failures']:
            print(f"\n⚠️  Critical Failures:")
            for failure in report['critical_failures']:
                print(f"\n   [{failure['id']}] {failure['error_type']} - Severity: {failure['severity']}")
                print(f"   Service: {failure['service']} ({failure['category']})")
                print(f"   Occurrences: {failure['occurrences']} over {failure['time_span']}")
                print(f"   Sample: {failure['sample_message'][:150]}...")

        print(f"\n📦 Failures by Category:")
        for cat, failures in report['failures_by_category'].items():
            if failures:
                print(f"\n   {cat.capitalize()} ({len(failures)} clusters):")
                for f in failures[:3]:
                    print(f"      - [{f['id']}] {f['error_type']}: {f['occurrences']}x (severity: {f['severity']})")

        print("\n" + "="*80)


def main():
    """Main execution"""
    import sys

    debug_dir = "/Users/nmudivar/Projects/work/debug"

    if len(sys.argv) > 1:
        debug_dir = sys.argv[1]

    print(f"\n🚀 Starting Log Parser MVP")
    print(f"📂 Debug directory: {debug_dir}\n")

    parser = IntelligentLogParser(debug_dir)

    # Parse all logs
    parser.parse_all_logs()

    # Detect failures
    parser.detect_failures()

    # Print summary
    parser.print_summary()

    # Save detailed report
    report = parser.generate_report()
    output_file = Path(debug_dir) / "data" / "log_analysis_report.json"
    output_file.parent.mkdir(exist_ok=True)

    with open(output_file, 'w') as f:
        json.dump(report, f, indent=2)

    print(f"\n💾 Detailed report saved to: {output_file}")

    # Save categorized logs
    for category in LogCategory:
        logs = parser.categorized_logs[category]
        if logs:
            cat_file = Path(debug_dir) / "data" / f"{category.value}_logs.json"
            with open(cat_file, 'w') as f:
                json.dump([{
                    'timestamp': e.timestamp.isoformat() if e.timestamp else None,
                    'level': e.level,
                    'service': e.service,
                    'message': e.message,
                    'file_path': e.file_path,
                } for e in logs[:1000]], f, indent=2)  # Limit to first 1000

            print(f"   - {category.value}_logs.json ({len(logs)} entries)")


if __name__ == "__main__":
    main()
