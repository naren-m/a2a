# Log Parser Project Structure

## Directory Overview

```
logparser/
├── Core Modules (v6)
│   ├── log_parser_v6.py           # Data structures, parsers, groupers (30,676 bytes)
│   ├── log_parser_v6_main.py      # Main entry point (9,583 bytes)
│   └── analyze_findings.py        # Analysis utilities (8,964 bytes)
│
├── Enhancement Modules
│   ├── confidence_scorer.py       # 4-factor confidence scoring (7,610 bytes)
│   ├── impact_assessor.py         # 5-factor impact assessment (7,385 bytes)
│   ├── prediction_detector.py     # Pattern detection (5,316 bytes)
│   ├── baseline_manager.py        # Baseline learning (5,861 bytes)
│   └── correlation_finder.py      # Correlation discovery (4,412 bytes)
│
├── Tests
│   ├── tests/conftest.py          # Shared fixtures
│   ├── tests/test_confidence_scorer.py    # 8 tests
│   ├── tests/test_impact_assessor.py      # 7 tests
│   ├── tests/test_baseline_manager.py     # 5 tests
│   ├── tests/test_prediction_detector.py  # 3 tests
│   └── tests/test_correlation_finder.py   # 3 tests
│
├── Documentation
│   ├── README.md                  # Main user guide
│   ├── CLEANUP_SUMMARY.md         # Cleanup report
│   └── PROJECT_STRUCTURE.md       # This file
│
├── Archive
│   ├── archive/                   # Old versions (v1-v5)
│   │   ├── README.md
│   │   └── log_parser_*.py (5 versions)
│   │
│   └── docs/archive/              # Historical docs
│       ├── README.md
│       ├── IMPLEMENTATION_SUMMARY.md
│       ├── PARSER_IMPROVEMENTS.md
│       ├── log-parser-design-brainstorm.md
│       ├── RCA_ARCHITECTURE_ANALYSIS_REPORT.md
│       ├── RCA_INTEGRATION_GUIDE.md
│       └── validation_report.md
│
└── Planning Docs
    └── docs/plans/
        ├── 2025-02-07-llm-enhancement-design.md
        ├── 2025-02-07-log-parser-v6-design.md
        └── 2025-02-07-log-parser-v6-implementation.md
```

## Module Dependencies

```
log_parser_v6_main.py
    ├── log_parser_v6.py (data structures)
    ├── confidence_scorer.py
    ├── impact_assessor.py
    ├── prediction_detector.py
    ├── baseline_manager.py
    └── correlation_finder.py

All enhancement modules depend on:
    └── log_parser_v6.py (FailureGroup, service tiers, etc.)
```

## Key Components

### Core Module (log_parser_v6.py)
- **Data Classes**: LogEntry, FailureGroup, ConfidenceBreakdown, ImpactMetrics, PredictionFlag, CorrelationWarning, AnomalyStatus, Predictions
- **Enums**: LogCategory, AnomalyLevel
- **Constants**: TIER_1_SERVICES, TIER_2_SERVICES, TIER_3_SERVICES
- **Classes**: LogAnalyzer (parser), FailureGrouper (clustering)

### Enhancement Modules
Each module is a standalone class that enhances FailureGroup objects:
- **ConfidenceScorer**: Calculates 4-factor confidence score
- **ImpactAssessor**: Calculates 5-factor impact score
- **PredictionDetector**: Detects acceleration, bursting, threshold patterns
- **BaselineManager**: Manages historical baseline and anomaly classification
- **CorrelationFinder**: Discovers temporal correlations between failure groups

### Main Entry Point (log_parser_v6_main.py)
- Orchestrates all enhancement modules
- Parses command-line arguments
- Outputs enhanced JSON analysis

## Usage

### As a Script
```bash
# Basic usage
python logparser/log_parser_v6_main.py /path/to/logs

# With options
python logparser/log_parser_v6_main.py /path/to/logs \
    --output analysis.json \
    --baseline-dir ~/.my_baselines \
    --no-baseline-update
```

### As a Module
```python
from logparser.log_parser_v6_main import LogParserV6

# Initialize parser
parser = LogParserV6(baseline_dir="~/.baselines")

# Analyze logs
results = parser.analyze_directory("/path/to/logs")

# Access enhanced data
for group in results["groups"]:
    print(f"Confidence: {group['confidence']['score']}")
    print(f"Impact: {group['impact']['total']}")
```

## Testing

```bash
# Run all tests
python -m pytest logparser/tests/ -v

# Run specific test suite
python -m pytest logparser/tests/test_confidence_scorer.py -v

# Run with coverage
python -m pytest logparser/tests/ --cov=logparser --cov-report=html
```

## File Sizes

### Active Code
- Total Python code: ~79KB
- Total documentation: ~15KB
- Total tests: ~23KB

### Archived
- Old versions: ~138KB (5 files)
- Historical docs: ~92KB (7 files)

## Version History

- **v6** (current) - ML enhancements, baseline learning, correlations
- **v5** (archived) - Proven parsing logic
- **v4** (archived) - Performance improvements
- **v3** (archived) - Enhanced clustering
- **v2** (archived) - Initial improvements
- **mvp** (archived) - Initial prototype

## Code Quality

- ✅ All 26 tests passing
- ✅ No code duplication
- ✅ Clear separation of concerns
- ✅ Type hints on public APIs
- ✅ Comprehensive documentation
- ✅ Atomic file operations
- ✅ Error handling throughout

## Future Enhancements

See CLEANUP_SUMMARY.md for recommended next steps.
