# Agent Project Workspace

**Project Type**: Multi-Project Workspace
**Purpose**: Collection of AI agent-related projects

## ⚠️ Important: This is NOT a git repository
`agent_proj` is a workspace directory containing multiple independent projects.
Each sub-project may have its own git repository.

## Project Structure

```
agent_proj/                    (workspace - NOT a git repo)
├── agent_tracer/             (tracing library)
├── a2a/                      (agent-to-agent communication)
├── JenkinsMonitor/           (✓ git repo)
├── debug_agent/              (✓ git repo)
├── logparser/                (log parsing and analysis)
├── examples/                 (shared examples)
├── tests/                    (shared tests)
└── docs/                     (shared documentation)
```

## Sub-Projects

### 1. **agent_tracer** - Universal Tracing Library
- **Purpose**: Generic tracing for any AI agent system
- **Features**: Hierarchical traces, flexible metadata, JSONB storage
- **Storage**: File-based and PostgreSQL backends

### 2. **a2a** - Agent-to-Agent Communication
- **Purpose**: Communication protocol and system for agent collaboration
- **Features**: Message passing, coordination, shared context

### 3. **JenkinsMonitor** (git repo)
- **Purpose**: Jenkins monitoring and integration
- **Features**: Build monitoring, failure analysis, MCP server

### 4. **debug_agent** (git repo)
- **Purpose**: RCA (Root Cause Analysis) agent
- **Features**: Automated debugging, A2A protocol, system analysis

### 5. **logparser** - Log Analysis
- **Purpose**: Log parsing and RCA analysis
- **Features**: Heuristic analysis, LLM enhancement, structured output

## Shared Resources

### examples/
Shared example code and demos across projects

### tests/
Cross-project integration tests

### docs/
Shared documentation and architecture decisions

## Development Guidelines

1. **Workspace Management**: Each sub-project is independent
2. **Git**: Only some sub-projects have git repos (JenkinsMonitor, debug_agent)
3. **Dependencies**: Sub-projects may depend on each other
4. **Documentation**: Keep project-specific docs in sub-project directories

## Working with Sub-Projects

**agent_tracer**:
```bash
cd agent_tracer
pip install -e .
```

**a2a**:
```bash
cd a2a
make setup
```

**JenkinsMonitor** (git repo):
```bash
cd JenkinsMonitor
git status
```

**debug_agent** (git repo):
```bash
cd debug_agent
git status
```

**logparser**:
```bash
cd logparser
# Uses agent_tracer for tracing
```

## Important Notes

- ⚠️ **agent_proj is NOT a git repository** - it's a workspace
- Each sub-project is independent and may have its own git repo
- Shared resources (examples, tests, docs) are at the workspace level
- agent_tracer is the foundational library used by other projects
