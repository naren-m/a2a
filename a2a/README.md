# Agent-to-Agent (A2A) Communication System

**Real multi-agent system with full tracing of agent interactions**

## What Is This?

A complete **Agent-to-Agent (A2A) communication system** where multiple AI agents:
- 🤝 **Communicate** with each other via messages
- 🎯 **Coordinate** to solve complex tasks
- 🔄 **Delegate** work to specialist agents
- 📊 **Trace** every interaction using Agent Tracer

## System Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   AgentRegistry                          │
│           (Routes messages between agents)               │
└─────────────────────────────────────────────────────────┘
                           │
        ┌──────────────────┼──────────────────┐
        │                  │                  │
        ▼                  ▼                  ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ Coordinator  │  │   Research   │  │   Analysis   │
│    Agent     │◄─┤    Agent     │◄─┤    Agent     │
│              │  │              │  │              │
│ Breaks down  │  │  Gathers     │  │  Analyzes    │
│ tasks &      │  │  information │  │  patterns &  │
│ delegates    │  │  & data      │  │  insights    │
└──────────────┘  └──────────────┘  └──────────────┘
        │
        ▼
┌──────────────┐
│  Synthesis   │
│    Agent     │
│              │
│  Combines    │
│  results     │
└──────────────┘
```

## Agents

### 1. **Coordinator Agent** (`CoordinatorAgent`)
- **Role**: Task decomposition and delegation
- **Capabilities**:
  - Analyzes complex tasks
  - Breaks them into subtasks
  - Delegates to specialist agents
  - Coordinates responses
- **Communication**: Sends TASK_REQUEST, receives TASK_RESPONSE

### 2. **Research Agent** (`ResearchAgent`)
- **Role**: Information gathering
- **Capabilities**:
  - Conducts research on topics
  - Gathers data from multiple sources
  - Can request help from other agents
- **Communication**: Can send HELP_REQUEST to other agents

### 3. **Analysis Agent** (`AnalysisAgent`)
- **Role**: Data analysis and pattern recognition
- **Capabilities**:
  - Analyzes research data
  - Identifies patterns and insights
  - Provides confidence scores
- **Communication**: Responds to TASK_REQUEST and HELP_REQUEST

### 4. **Synthesis Agent** (`SynthesisAgent`)
- **Role**: Result combination and final output
- **Capabilities**:
  - Combines research and analysis
  - Creates final summaries
  - Generates recommendations
- **Communication**: Receives all previous results

## Message Types

```python
class MessageType(Enum):
    TASK_REQUEST    # Request agent to perform a task
    TASK_RESPONSE   # Response with task results
    HELP_REQUEST    # Request assistance from another agent
    HELP_RESPONSE   # Response to help request
    STATUS_UPDATE   # Status notification
    ERROR           # Error notification
```

## How It Works

### Example Workflow: Research Task

```
1. User submits task: "Impact of AI on software development"

2. Coordinator receives task
   ├─> Analyzes complexity
   ├─> Creates subtasks
   └─> Begins delegation

3. Coordinator → Research Agent
   ├─> "Conduct research on AI impact"
   └─> Research Agent processes
       ├─> Gathers 12 sources
       ├─> Requests help from Analysis Agent (optional)
       └─> Returns research findings

4. Coordinator → Analysis Agent
   ├─> "Analyze research data for patterns"
   └─> Analysis Agent processes
       ├─> Identifies 8 patterns
       ├─> Generates insights
       └─> Returns analysis results

5. Coordinator → Synthesis Agent
   ├─> "Combine research + analysis"
   └─> Synthesis Agent processes
       ├─> Creates summary
       ├─> Generates recommendations
       └─> Returns final output

6. Coordinator returns final result
```

### Message Flow

```
Coordinator:  TASK_REQUEST → Research Agent
Research:     HELP_REQUEST → Analysis Agent (optional)
Research:     TASK_RESPONSE → Coordinator
Coordinator:  TASK_REQUEST → Analysis Agent
Analysis:     TASK_RESPONSE → Coordinator
Coordinator:  TASK_REQUEST → Synthesis Agent
Synthesis:    TASK_RESPONSE → Coordinator
```

## Full Tracing

Every agent interaction is traced:

### Traced Elements:
- ✅ **Message Sends** - When/what/to whom
- ✅ **Message Receives** - When/what/from whom
- ✅ **Task Processing** - Agent work with timing
- ✅ **Decisions** - Why agents chose specific approaches
- ✅ **Artifacts** - Research data, analysis results, final outputs
- ✅ **Coordination** - How coordinator manages workflow

### Trace Structure:

```
Trace: A2A Workflow
│
├── Span: A2A Workflow Execution
│   ├── Span: Coordinate Task
│   │   ├── Step: Analyze Task Complexity
│   │   ├── Span: Send Message (to research_agent)
│   │   │   ├── Step: Send task_request
│   │   │   └── Artifact: Message msg_abc123
│   │   ├── Span: Send Message (to analysis_agent)
│   │   └── Decision: Task Decomposition Strategy
│   │
│   ├── Span: Research Task
│   │   ├── Span: Receive Message (from coordinator)
│   │   ├── Step: Gather Information
│   │   └── Artifact: Research Findings
│   │
│   ├── Span: Analysis Task
│   │   ├── Step: Pattern Recognition
│   │   ├── Decision: Analysis Approach
│   │   └── Artifact: Analysis Results
│   │
│   └── Span: Synthesis Task
│       ├── Step: Combine Results
│       └── Artifact: Final Synthesis
```

## Running the System

### Installation:

```bash
# Install A2A system and dependencies
cd a2a
make install
```

### Quick Start:

```bash
# Run the main A2A demo (4 agents coordinating)
make demo

# Or run directly
python3 a2a_system.py
```

### Run Examples:

```bash
# Simple 2-agent communication
make demo-simple

# Coordinator pattern demonstration
make example-coordinator

# Custom agent creation guide
make example-custom

# Run all demos
make demo-all
```

### Testing:

```bash
# Run all tests
make test

# Run only unit tests
make test-unit

# Run only integration tests
make test-integration
```

### Cleanup:

```bash
# Clean up trace files and cache
make clean

# Clean everything including pytest cache
make clean-all
```

## Example Output

```
🤖 Agent-to-Agent (A2A) Communication System

🤖 Creating agents...
  ✓ Registered: coordinator (Task Coordinator)
  ✓ Registered: research_agent (Research Specialist)
  ✓ Registered: analysis_agent (Analysis Specialist)
  ✓ Registered: synthesis_agent (Synthesis Specialist)

🚀 Starting A2A Workflow

🎯 coordinator: Analyzing task...
  📋 Delegating research task...
  📤 coordinator → research_agent: task_request

🔍 research_agent: Researching...
  ✅ Research complete!
  📤 research_agent → coordinator: task_response

📊 analysis_agent: Analyzing...
  ✅ Analysis complete!
  📤 analysis_agent → coordinator: task_response

🧩 synthesis_agent: Synthesizing...
  ✅ Synthesis complete!
  📤 synthesis_agent → coordinator: task_response

✅ A2A Workflow Complete!

📊 System Statistics:
  Agents: 4
  Messages exchanged: 7
```

## Key Features

### 1. **Real Agent Communication**
- Agents send/receive actual messages
- Message routing through registry
- Support for different message types

### 2. **Task Delegation**
- Coordinator breaks down complex tasks
- Specialist agents handle specific work
- Results flow back to coordinator

### 3. **Agent Autonomy**
- Each agent makes its own decisions
- Agents can request help from others
- Independent processing logic

### 4. **Complete Tracing**
- Every message logged
- All processing steps captured
- Full audit trail of interactions

### 5. **Extensible Design**
- Easy to add new agent types
- Simple message protocol
- Pluggable agent behaviors

## Architecture Details

### BaseAgent Class

All agents inherit from `BaseAgent`:

```python
class BaseAgent:
    - agent_id: Unique identifier
    - role: Agent's specialization
    - trace_client: For logging
    - registry: For sending messages

    Methods:
    - send_message(): Send to another agent
    - receive_message(): Receive from another agent
    - process(): Override in subclasses
```

### AgentRegistry

Central message router:

```python
class AgentRegistry:
    - agents: Dict of all registered agents
    - message_log: History of all messages

    Methods:
    - register(): Add new agent
    - deliver_message(): Route to recipient
    - get_stats(): System statistics
```

## Customization

### Add New Agent Type:

```python
class CustomAgent(BaseAgent):
    def process(self, task: Dict[str, Any]) -> Dict[str, Any]:
        with self.trace_client.span("Custom Task", "custom"):
            # Your agent logic here
            result = do_custom_work(task)

            # Send messages to other agents if needed
            self.send_message(
                recipient="other_agent",
                msg_type=MessageType.TASK_REQUEST,
                content={"data": "..."}
            )

            return result
```

### Register and Use:

```python
custom = CustomAgent("custom_agent", "Custom Specialist", trace_client, registry)
registry.register(custom)

# Send it work
coordinator.send_message(
    recipient="custom_agent",
    msg_type=MessageType.TASK_REQUEST,
    content={"task": "custom_work"}
)
```

## Use Cases

1. **Complex Task Decomposition** - Break large tasks into manageable pieces
2. **Multi-Domain Problems** - Leverage specialized agents for different domains
3. **Collaborative Problem Solving** - Agents work together on solutions
4. **Workflow Orchestration** - Coordinate multi-step processes
5. **Distributed Processing** - Parallel work across multiple agents

## Comparison

### Before (Simple Demo):
```
Single agent simulation
No real communication
Just demonstration of tracing
```

### Now (A2A System):
```
✅ 4 real agents
✅ 7+ messages exchanged
✅ Actual task delegation
✅ Real coordination
✅ Complete interaction tracing
```

## Next Steps

1. **Add More Agents** - Create domain-specific specialists
2. **Async Communication** - Make message passing asynchronous
3. **External AI** - Integrate with real LLMs (GPT, Claude, etc.)
4. **Advanced Coordination** - Add negotiation, consensus building
5. **Persistence** - Save agent state and conversation history

## Project Structure

```
a2a/
├── a2a_system.py          # Core A2A implementation
├── __init__.py            # Package exports
├── requirements.txt       # Dependencies
├── Makefile              # Build commands
├── README.md             # This file
├── examples/
│   ├── __init__.py
│   ├── simple_a2a.py             # Basic 2-agent example
│   ├── coordinator_example.py    # Coordinator pattern
│   └── custom_agent_example.py   # Custom agent creation
└── tests/
    ├── __init__.py
    ├── test_agents.py            # Agent unit tests
    ├── test_messages.py          # Message system tests
    └── test_integration.py       # Integration tests
```

## Testing

The A2A system includes comprehensive tests:

### Run All Tests:
```bash
make test
```

### Run Specific Test Suites:
```bash
make test-unit          # Agent and message unit tests
make test-integration   # Full workflow integration tests
```

### Test Coverage:
- **Unit Tests** (test_agents.py, test_messages.py):
  - Agent creation and registration
  - Message sending and delivery
  - Message logging and types
  - Individual agent processing
  - Registry statistics

- **Integration Tests** (test_integration.py):
  - Full workflow with all 4 agents
  - Multi-agent communication patterns
  - Error handling and edge cases
  - Trace completeness verification
  - Message flow validation

## Examples

The `examples/` directory contains practical demonstrations:

### 1. Simple A2A (`simple_a2a.py`)
**Run:** `make demo-simple`

Basic two-agent communication showing:
- Direct message passing
- Help requests between agents
- Simple coordination

### 2. Coordinator Pattern (`coordinator_example.py`)
**Run:** `make example-coordinator`

Demonstrates task delegation:
- Complex task decomposition
- Coordinator managing multiple agents
- Result aggregation
- Full workflow orchestration

### 3. Custom Agents (`custom_agent_example.py`)
**Run:** `make example-custom`

Shows how to create your own agents:
- Extending BaseAgent class
- Implementing custom processing logic
- Specialized agent behaviors
- Integration with the system

## Summary

**You now have:**
- ✅ Real Agent-to-Agent communication system
- ✅ Multiple agents working together
- ✅ Full tracing of all interactions
- ✅ Extensible architecture for adding more agents
- ✅ Complete audit trail of agent decisions

**This is a REAL A2A system**, not a simulation! 🚀
