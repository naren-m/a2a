"""Setup configuration for A2A Traced.

Note: This file exists for backwards compatibility.
Modern installations should use pyproject.toml (PEP 621).
"""

from setuptools import setup, find_packages

setup(
    name="a2a-traced",
    version="1.0.0",
    description="Traced wrapper for a2a-python with full observability",
    long_description=open("README.md").read(),
    long_description_content_type="text/markdown",
    author="Agent Tracer Project",
    license="MIT",
    url="https://github.com/a2aproject/a2a-python",
    packages=find_packages(exclude=["tests", "tests.*"]),
    python_requires=">=3.11",
    install_requires=[
        "agent-tracer>=0.1.0",
        "a2a-sdk @ git+https://github.com/a2aproject/a2a-python.git@v0.3.22",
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
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
    ],
)
