import pytest
import sys
from pathlib import Path
from datetime import datetime

# Add parent directory to path to import log_parser_v6
sys.path.insert(0, str(Path(__file__).parent.parent))

from log_parser_v6 import LogEntry, FailureGroup, LogCategory

@pytest.fixture
def sample_log_entry():
    """Sample LogEntry for testing."""
    return LogEntry(
        timestamp=datetime(2025, 9, 17, 15, 53, 37),
        level="ERROR",
        message="failed to get namespace",
        service="kubese-admission",
        file_path="logs/k8/admission/kubese-admission.log",
        category=LogCategory.K8S,
        raw_line='{"level":"error","message":"failed to get namespace"}',
        source_file="resource.go",
        source_line=835
    )

@pytest.fixture
def sample_failure_group(sample_log_entry):
    """Sample FailureGroup for testing."""
    return FailureGroup(
        id="FG4301",
        service="kubese-admission",
        error_pattern="failed_to_get_namespace",
        time_window_start=datetime(2025, 9, 17, 15, 53, 37),
        time_window_end=datetime(2025, 9, 17, 17, 12, 35),
        occurrences=1367,
        category=LogCategory.K8S,
        all_occurrences=[sample_log_entry],
        code_locations=[{"file": "resource.go", "line": 835}]
    )
