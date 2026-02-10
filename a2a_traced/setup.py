"""Setup configuration for A2A Traced."""

from setuptools import setup, find_packages

setup(
    name="a2a-traced",
    version="1.0.0",
    description="Traced wrapper for a2a-python with full observability",
    packages=find_packages(exclude=["tests", "tests.*"]),
    python_requires=">=3.11",
    install_requires=[
        "agent-tracer>=0.1.0",
        "a2a>=0.3.22",
        "pydantic>=2.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.0.0",
            "pytest-asyncio>=0.21.0",
            "pytest-mock>=3.11.0",
        ],
        "llm": [
            "openai>=1.0.0",
        ],
    },
)
