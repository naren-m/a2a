#!/usr/bin/env python3
"""
Agent Tracer - Setup Script
Delegates to agent_tracer/setup.py for actual package installation
"""

if __name__ == "__main__":
    import sys
    import subprocess

    # Install the agent_tracer package
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-e", "agent_tracer/"])
