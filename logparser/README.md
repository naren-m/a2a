# Log Parser v6 - Intelligent Log Analysis System

Intelligent log analysis with machine learning capabilities, providing confidence scoring, impact assessment, predictive patterns, baseline learning, and correlation discovery.

## 🎯 Key Features

### Statistical Enhancements
1. **Confidence Scoring** (4 weighted factors: 40/30/20/10)
   - Repetition consistency (coefficient of variation)
   - Signature stability (string similarity)
   - Code specificity (location concentration)
   - Service impact (tier-based criticality)

2. **Impact Assessment** (5 weighted factors: 30/20/30/10/10)
   - Duration scoring (transient/sustained/chronic)
   - Density scoring (errors per minute)
   - Service tier classification (1-4)
   - Blocked operations detection (7 operation types)
   - Cascade risk assessment

3. **Predictive Pattern Detection**
   - Error rate acceleration (2x+ increase detection)
   - Bursting patterns (concentrated error bursts)
   - Critical threshold monitoring (tier-based)
   - Confidence scoring and severity classification

4. **Baseline Learning & Anomaly Detection**
   - Incremental learning in ~/.log_parser/baseline.json
   - Percentile-based classification (P25, P75, max)
   - Anomaly detection (normal, elevated, high, anomalous)
   - Historical trend analysis

5. **Correlation Discovery**
   - Temporal relationship detection
   - Simultaneous/sequential failure identification
   - Correlation strength calculation
   - Actionable investigation suggestions

## 📦 Installation

### Requirements
- Python 3.8+
- pytest (for testing)
- log_parser_v5.py (for proven parsing logic)

### Setup
```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install pytest for testing
pip install pytest

# Verify installation
pytest tests/ -v
```

## 🚀 Usage

### Basic Usage
```bash
# Analyze logs with default settings
python log_parser_v6_main.py /path/to/logs

# Specify output file
python log_parser_v6_main.py /path/to/logs --output my_analysis.json

# Disable baseline learning for this run
python log_parser_v6_main.py /path/to/logs --no-baseline-update

# Use custom baseline directory
python log_parser_v6_main.py /path/to/logs --baseline-dir /custom/path
```

### Output Format
The analysis produces enhanced JSON with all v6 fields:

```json
{
  "summary": {
    "total_log_entries": 95762,
    "total_error_entries": 5195,
    "failure_groups_count": 21,
    "high_confidence_issues": 15,
    "critical_impact_issues": 8,
    "anomalous_patterns": 3
  },
  "failure_groups": [
    {
      "id": "FG4301",
      "service": "kubese-admission",
      "error_pattern": "failed_to_get_namespace",
      "occurrences": 1367,
      "confidence_score": 92.5,
      "confidence_breakdown": {
        "repetition_consistency": 95.0,
        "signature_stability": 98.0,
        "code_specificity": 90.0,
        "service_impact": 95.0
      },
      "impact_metrics": {
        "impact_score": 85.3,
        "duration_minutes": 1350,
        "error_rate_per_min": 1.01,
        "service_tier": 1,
        "blocked_operations": ["namespace_access", "api_access"],
        "cascade_risk": "high"
      },
      "anomaly_status": {
        "classification": "anomalous",
        "severity": "critical",
        "message": "Anomalous: 1367 (exceeds historical max of 800 by 71%)",
        "baseline_comparison": {
          "current": 1367,
          "median": 150,
          "p75": 250,
          "max": 800
        }
      },
      "predictions": {
        "flags": [
          {
            "type": "error_rate_acceleration",
            "severity": "warning",
            "confidence": 82.5,
            "message": "Error rate accelerating: 0.5/min → 1.5/min (3.0x increase)"
          }
        ],
        "correlation_warnings": [
          {
            "correlation_id": "FG4301↔FG9580",
            "message": "Correlated with cachemgr/failed_to_get_node (simultaneous)",
            "correlation_strength": 0.87,
            "action": "Investigate common root cause"
          }
        ]
      }
    }
  ],
  "version": "6.0.0",
  "enhancements": [
    "confidence_scoring",
    "impact_assessment",
    "predictive_patterns",
    "baseline_learning",
    "correlation_discovery"
  ]
}
```

## 🏗️ Architecture

### Module Organization
```
log_parser_v6/
├── log_parser_v6.py              # Enhanced data structures
├── log_parser_v6_main.py         # Main integration script
├── confidence_scorer.py          # Confidence scoring module
├── impact_assessor.py            # Impact assessment module
├── prediction_detector.py        # Pattern detection module
├── baseline_manager.py           # Baseline learning module
├── correlation_finder.py         # Correlation discovery module
└── tests/                        # Comprehensive test suite
    ├── test_confidence_scorer.py
    ├── test_impact_assessor.py
    ├── test_prediction_detector.py
    ├── test_baseline_manager.py
    └── test_correlation_finder.py
```

### Data Flow
```
1. Parse Logs (v5 logic)
   ↓
2. Group Failures (v5 logic)
   ↓
3. Enhance with Confidence Scoring
   ↓
4. Enhance with Impact Assessment
   ↓
5. Detect Predictive Patterns
   ↓
6. Classify Anomalies (baseline comparison)
   ↓
7. Find Correlations
   ↓
8. Update Baseline Knowledge
   ↓
9. Output Enhanced JSON
```

## 🧪 Testing

### Run All Tests
```bash
source venv/bin/activate
pytest tests/ -v
```

### Test Coverage
- **26 tests** covering all modules
- **100% pass rate**
- Comprehensive edge case coverage

### Test Organization
- `test_confidence_scorer.py`: 8 tests (repetition, signature, code, service)
- `test_impact_assessor.py`: 7 tests (duration, density, operations, cascade)
- `test_prediction_detector.py`: 3 tests (acceleration, bursting, thresholds)
- `test_baseline_manager.py`: 5 tests (storage, accumulation, anomaly detection)
- `test_correlation_finder.py`: 3 tests (simultaneous, sequential, no correlation)

## 📊 Performance Characteristics

### Confidence Scoring
- **Time Complexity**: O(n) per failure group (n = occurrences)
- **Space Complexity**: O(1) additional memory
- **Optimizations**: Sample limits (20 messages for signature stability)

### Impact Assessment
- **Time Complexity**: O(n) per failure group
- **Blocked Operations**: Samples up to 10 messages for performance
- **Service Tiers**: O(1) lookup with predefined sets

### Prediction Detection
- **Acceleration**: O(n) with third-based sampling
- **Bursting**: O(n) single-pass window algorithm
- **Thresholds**: O(1) tier-based lookup

### Baseline Learning
- **Storage**: Append-only JSON (~1KB per pattern)
- **Accumulation**: O(1) append + O(n) stats recalculation
- **Classification**: O(1) percentile-based lookup

### Correlation Discovery
- **Time Complexity**: O(m²) for m failure groups
- **Optimizations**: Early termination on low overlap
- **Typical Performance**: <100ms for 20 groups

## 🎓 Design Decisions

### Why TDD Approach?
- Ensures correctness from the start
- Documents expected behavior
- Enables confident refactoring
- Catches regressions immediately

### Why Weighted Scoring?
- Balances multiple factors fairly
- Allows tuning based on importance
- Provides transparent scoring breakdown
- Enables confidence calibration

### Why Baseline Learning?
- Distinguishes normal from anomalous
- Adapts to system evolution
- No manual threshold configuration
- Incremental knowledge accumulation

### Why Percentile-Based Classification?
- Robust to outliers
- Intuitive interpretation (P75 = "usual max")
- Statistical rigor
- Works with small sample sizes (≥3 runs)

## 🔄 Improvements Over v5

| Feature | v5 | v6 |
|---------|----|----|
| Confidence scoring | ❌ | ✅ 4-factor weighted |
| Impact assessment | ❌ | ✅ 5-factor comprehensive |
| Predictive patterns | ❌ | ✅ 3 detection types |
| Baseline learning | ❌ | ✅ Incremental + percentile |
| Anomaly detection | ❌ | ✅ 4-level classification |
| Correlation discovery | ❌ | ✅ Temporal relationships |
| Test coverage | Partial | ✅ 26 comprehensive tests |

## 📝 Future Enhancements

### Potential Improvements
1. **LLM Integration** (from design doc)
   - Root cause hypothesis generation
   - Structured output with Outlines library
   - Correlation chain batching
   - Cross-group context analysis

2. **Additional Patterns**
   - Memory leak detection
   - Resource exhaustion patterns
   - Deadlock indicators
   - Performance degradation trends

3. **Enhanced Correlations**
   - Multi-hop cascade chains
   - Service dependency graphs
   - Root cause vs symptom classification
   - Automated remediation suggestions

4. **Visualization**
   - Time-series error rate graphs
   - Correlation network diagrams
   - Anomaly heatmaps
   - Interactive dashboards

## 📄 License

This is an internal tool. See project documentation for usage guidelines.

## 🤝 Contributing

### Development Workflow
1. Write tests first (TDD)
2. Implement minimum code to pass
3. Run full test suite
4. Commit with descriptive message
5. Document any API changes

### Commit Message Format
```
feat: add feature description

- Detailed change 1
- Detailed change 2
- Test coverage

Co-Authored-By: Claude Sonnet 4.5 <noreply@anthropic.com>
```

## 📞 Support

For questions or issues:
1. Check this README
2. Review design documents in `docs/plans/`
3. Examine test cases for usage examples
4. Review validation report for accuracy verification

---

**Version**: 6.0.0
**Status**: ✅ Production Ready (26/26 tests passing)
**Last Updated**: 2026-02-07
