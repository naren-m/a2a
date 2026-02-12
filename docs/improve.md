# Project Review: RCA Agent + Jenkins Monitor

**Reviewed**: February 7, 2026
**Scope**: `debug_agent/` (RCA architecture, A2A protocol, Excalidraw diagram) + `JenkinsMonitor/` (Jenkins integration, MCP server)

---

## Overall Assessment

The core idea is solid: deterministic heuristics (JenkinsMonitor) handled by plain code, exposed as an MCP server for the AI agent (debug_agent/RCA_Agent) to call as tools. The architecture documentation is thorough and well-thought-out. There are, however, critical security issues to fix immediately and several gaps between what's documented and what's implemented.

---

## 1. CRITICAL: Exposed Credentials (Fix Immediately)

Jenkins API tokens are hardcoded in multiple committed files. These need to be rotated right now.

**Files affected:**

- `JenkinsMonitor/.env.example` contains real credentials (`JENKINS_TOKEN=11d39d8eaf...`). This should only have placeholders like `your_api_token_here`.
- `JenkinsMonitor/mcp-config.json` has the same token hardcoded in the args array (`--jenkins-password=11d39d8eaf...`).
- `JenkinsMonitor/create_mermaid_tree.py` (line ~293) has a *different* token hardcoded directly in the HTTPBasicAuth call.
- `debug_agent/scripts/explore_jenkins_structure.py` hardcodes the absolute path `/Users/nmudivar/Projects/work/agent_proj/JenkinsMonitor`, which leaks username and directory structure.

**What to do:**

2. Replace all hardcoded credentials with `os.getenv('JENKINS_USER')` / `os.getenv('JENKINS_TOKEN')`.
3. Make `.env.example` contain only placeholder values.
4. Verify git history -- if these were committed, you may need to scrub them with `git filter-branch` or BFG Repo Cleaner.
5. Consider adding a pre-commit hook (e.g., `detect-secrets`) to prevent this in the future.

---

## 2. Excalidraw Diagram Review (`RCA_Agent/default/RCA_Agent.excalidraw`)

I parsed the full Excalidraw JSON. Here's what the diagram depicts and my comments:

### What it shows

The diagram lays out 4 phases flowing top-to-bottom, with an Investigation Context (shared state) running along the right side:

**Trigger** -> Jenkins Build Failure (red) triggers the RCA Pipeline Manager (blue), which reads/writes to the Investigation Context (green, shared state).

**Phase 1 - Data Collection** (3 orange boxes): Test Identifier (microservice, test suite, test failed), Jenkins Agent (show tech, test reports/console), K8s Log Collector (pod logs, events, error patterns). The Pipeline Manager fans out to all three.

**Phase 2 - Analysis** (4 purple boxes): Code Expert (test-to-code map, dependencies, code owners), Git Tracker (recent commits, change analysis, risk scoring), Memory Bank (historical RCAs, fingerprints, pattern match), K8s Log Analyzer (pod logs, events, errors). Test Identifier feeds into Code Expert.

**Phase 3 - Synthesis** (1 green box): Report Generator produces root cause + confidence score + recommended actions. All analysis agents feed into it.

**Phase 4 - Delivery & Learn** (3 boxes): Webex Notification, Dashboard, and Human Feedback. The feedback loop goes from Human Feedback back up to Memory Bank.

There's a color-coded legend and a context flow annotation.

### Issues in the diagram

1. **Truncated text in K8s Log Analyzer**: The box reads "Error p" instead of "Error patterns". Looks like the text got cut off during editing.

2. **Open question left in diagram**: The Memory Bank box contains the note "Should this be vector db? (chromadb)". This reads like a design note that was never resolved. The architecture spec (`RCA_Architecture_v2_Spec.md`) already says yes -- ChromaDB with 768-dim embeddings. Remove the question and commit to the decision.

3. **Two orphaned arrows**: There are two arrows (around x=2350, y=418-660) that don't connect to any boxes. They point into empty space to the right of the diagram. These are likely leftover artifacts from editing and should be deleted to keep the diagram clean.

4. **Phase numbering mismatch with spec**: The diagram shows Phases 1-4. The architecture spec describes 5 phases (Trigger as Phase 0, Collection as Phase 1, Analysis as Phase 2, Synthesis as Phase 3, Delivery as Phase 4). The discrepancy isn't a real problem -- the concepts match -- but it could confuse someone reading the spec and the diagram side by side. Consider aligning the numbering.

5. **K8s appears in both Phase 1 and Phase 2**: K8s Log Collector (collection) and K8s Log Analyzer (analysis) are separate boxes in separate phases. This is architecturally fine (collection vs. analysis is a valid split), but it's worth noting that the spec documents sometimes refer to these as a single "Kubernetes Agent." Make sure the implementation clearly separates the two roles.

6. **Missing quality gates**: The architecture spec emphasizes Collection Gate (60s timeout) and Analysis Gate (120s timeout) as important components. These don't appear in the diagram. Adding them between Phase 1->2 and Phase 2->3 would make the diagram more accurate.

7. **No error/timeout paths shown**: The spec describes what happens when agents timeout or fail. The diagram only shows the happy path. Consider adding dashed lines or annotations for error flows.

### What's good about the diagram

- Clean 4-phase vertical flow is easy to follow.
- Color coding is consistent and meaningful (orange=collection, purple=analysis, green=synthesis, blue=output, orange lines=feedback).
- The Investigation Context as a shared state running alongside all phases is a strong visual representation of the architecture.
- The feedback loop from Human Feedback back to Memory Bank clearly shows the learning mechanism.

---

## 3. JenkinsMonitor: Code Review

### What works well

- **Read-only guarantee is solid.** Every Jenkins API call uses `requests.get()` only. No POST, PUT, DELETE, or PATCH anywhere. The collector has clear docstring warnings about read-only nature. This is correctly implemented and matches the SAFETY_GUARANTEE.md document.

- **Module structure is clean.** The `collector -> parser -> reporter` pipeline is well-separated. Each module has a single responsibility.

- **Documentation is excellent.** The design.md, IMPLEMENTATION_PLAN.md, MCP_SETUP.md, SAFETY_GUARANTEE.md, and PERMISSION_REQUEST.md are thorough and well-written. These would give any new team member enough context to understand the project.

- **Exploration scripts are useful.** `explore_jobs.py`, `explore_job_tree.py`, `explore_specific_build.py`, and `create_mermaid_tree.py` are good investigation tools that demonstrate the Jenkins structure understanding needed for RCA.

### What needs work

**No actual MCP server implementation.** The MCP_SETUP.md describes using the external `mcp-jenkins` package (via `uvx mcp-jenkins`), and the mcp-config.json is configured for it, but there's no custom MCP server code in the repo that wraps your JenkinsMonitor logic. The design docs describe this as the core idea -- making the deterministic heuristics available as MCP tools -- but the bridge doesn't exist yet. You'd need something like:

```python
# jenkins_mcp_server.py (doesn't exist yet)
from mcp.server import FastMCP
from jenkins_monitor.collector import JenkinsCollector
from jenkins_monitor.parser import TestResultParser

mcp = FastMCP("jenkins-monitor")

@mcp.tool()
def get_build_failures(job_path: str) -> dict:
    """Get categorized test failures for a Jenkins job."""
    collector = JenkinsCollector(...)
    data = collector.collect_job_data(job_path)
    parser = TestResultParser()
    return parser.parse_test_results(data)

@mcp.tool()
def get_job_tree(job_path: str, build_number: int) -> dict:
    """Get the full job tree (parent + triggered sub-jobs) for a build."""
    ...
```

This is the most important missing piece for the overall architecture to work.

**Reporter is text-only.** `reporter.py` generates `.txt` files, not the HTML reports described in the design. Jinja2 is in requirements.txt but unused. The `templates/` directory is empty.

**No test coverage.** `tests/__init__.py` exists but there are no actual test files. The parser's keyword-based categorization especially needs unit tests to verify edge cases.

**No retry logic.** The collector makes single attempts with a 30-second timeout. For a production system talking to a corporate Jenkins instance, you want retries with exponential backoff.

**Parser categories are hardcoded in two places.** Both `parser.py` and `config.yaml` define failure categories. The parser should read from config as the single source of truth.

**No handling of in-progress builds.** `get_latest_build()` doesn't check if the build is still running. A running build has `result=null`, which would cause downstream issues.

---

## 4. Debug Agent / RCA Architecture

### What works well

- **A2A protocol is well-designed.** 15 message types across 5 categories, with Redis Pub/Sub for real-time events and Redis Streams for at-least-once delivery. The channel naming scheme (`rca:broadcast`, `rca:phase:{phase}`, `rca:agent:{agent_id}`) is clean.

- **The demo works.** `demo_a2a_flow.py` is a solid 623-line proof of concept that demonstrates the full message lifecycle, parallel agent execution, and context sharing.

- **Quality gates are a good idea.** The Collection Gate (60s timeout, minimum data requirements) and Analysis Gate (120s timeout) prevent the system from proceeding with insufficient data.

- **Confidence scoring formula is reasonable.** The weighted approach (code: 0.3, git: 0.25, k8s: 0.2, historical: 0.15, completeness: 0.1) gives appropriate weight to different evidence sources.

- **Jenkins job tree analysis** (`docs/jenkins_job_tree_analysis.md`, `docs/jenkins_job_tree_comparison.md`) shows deep understanding of the Jenkins structure. The finding that SANITIES takes 60-80% of build time and that sub-job results appear in console output (not API) is crucial for the RCA implementation.

### What needs work

**No actual agent implementations exist.** The demo is a simulation -- all data is mocked. None of the real agents (Test Identifier, Jenkins Agent, K8s Collector, Code Expert, Git Tracker, Memory Bank, Report Generator) are implemented. The entire `debug_agent` directory is documentation and planning with one demo script.

**No Redis deployment config.** The architecture depends on Redis for message bus and context store, but there's no docker-compose.yml, Redis config, or setup instructions.

**No Vector DB setup.** The Memory Bank agent requires ChromaDB (or alternative), but there's no configuration, schema, or setup for it.

**A2A protocol has no security layer.** No message encryption, no authentication between agents, no authorization (any agent can read/write any context). For an internal tool this might be okay initially, but it should be on the roadmap.

**The two projects don't actually connect.** `debug_agent` and `JenkinsMonitor` are separate git repos with no shared interface, no import path, and no integration contract. The bridge between "JenkinsMonitor collects data" and "RCA Agent uses that data" hasn't been built.

---

## 5. Architecture Consistency Check

| Aspect | Architecture Spec | Excalidraw Diagram | A2A Protocol | Demo Code | Status |
|--------|------------------|--------------------|-------------|-----------|--------|
| Phase count | 5 (0-4) | 4 (1-4) | 5 phases | 5 phases | Minor mismatch |
| Collection agents | 3 | 3 | 3 | 3 | Consistent |
| Analysis agents | 3 (Code Expert, Git Tracker, Memory Bank) + K8s moved to collection | 4 (includes K8s Log Analyzer) | 3+1 | Mocked | Diagram has extra K8s analyzer |
| Quality gates | Defined with timeouts | Not shown | Referenced | Mocked timers | Diagram missing |
| Confidence formula | Weighted (5 factors) | Shows "Confidence Score" | Not detailed | Not implemented | Spec only |
| Learning loop | Human feedback -> Vector DB | Human Feedback -> Memory Bank | Described | Not implemented | Consistent |
| Redis channels | 5 channel types | Not shown | Fully defined | Implemented | Protocol only |
| MCP integration | Mentioned in Jenkins docs | Not shown | Not covered | Not implemented | Missing from diagram |

The documents are about 90% consistent with each other. The main discrepancies are the phase numbering and whether K8s analysis is a separate phase-2 agent or folded into the phase-1 K8s collector.

---

## 6. Recommendations (Priority Order)

### Must Do (before any further development)

2. **Clean credentials from git history.** Use BFG Repo Cleaner.
3. **Build the MCP server bridge.** This is the core architectural idea -- JenkinsMonitor as MCP tools for the RCA agent. Without it, the two projects are disconnected. Use FastMCP to wrap the collector and parser.

### Should Do (next sprint)

4. **Implement at least one real agent end-to-end.** Start with Jenkins Agent since the collector already works. Have it read real data through the MCP server, process it, and write to the Investigation Context.
5. **Add unit tests for JenkinsMonitor.** Especially the parser's categorization logic. Mock the Jenkins API responses.
6. **Set up Redis** (docker-compose.yml) and verify the A2A protocol works with real message passing, not just the demo simulation.
7. **Fix the Excalidraw diagram** -- truncated text, orphaned arrows, add quality gates, resolve the Memory Bank question.

### Nice to Have (subsequent sprints)

8. **Implement HTML reports** in JenkinsMonitor (Phase 3 of that project's plan).
9. **Add retry logic** with exponential backoff to the collector.
10. **Add confidence scoring** to the parser's categorization (return matched keywords and confidence, not just category).
11. **Implement historical tracking** -- detect flaky tests, recurring failures, failure trends over time.
12. **Add A2A protocol security** -- TLS for Redis, HMAC message signing, per-agent ACLs.

---

## 7. Summary

The **architecture and documentation are strong** -- this is clearly well-thought-out and the A2A protocol design is particularly impressive. The **core thesis is sound**: deterministic heuristics in JenkinsMonitor exposed as MCP tools for the AI agent to use.

The main gap is that **implementation hasn't caught up to the design**. The debug_agent directory is almost entirely documentation with one demo script. The JenkinsMonitor has working collection and parsing code but no MCP server wrapping it, no tests, and no connection to the RCA agent.

The most impactful next step is building the MCP server that bridges JenkinsMonitor's deterministic logic with the RCA agent's AI capabilities. That's what makes the entire architecture real.
