#!/usr/bin/env python3
"""
LLM provider abstraction layer supporting multiple backends.

Provides a unified interface for structured output generation
across Ollama, OpenAI, and Anthropic.
"""

import os
import json
import logging
from abc import ABC, abstractmethod
from typing import Type, Dict, Any, List, Optional

import requests
import outlines
from ollama import Client as OllamaClient
from pydantic import BaseModel

try:
    from openai import OpenAI as OpenAIClient
    OPENAI_AVAILABLE = True
except ImportError:
    OpenAIClient = None
    OPENAI_AVAILABLE = False


logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    All providers must implement structured generation using Pydantic schemas.
    """

    @abstractmethod
    def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> BaseModel:
        """
        Generate structured output conforming to Pydantic schema.

        Args:
            prompt: Input prompt for the LLM
            schema: Pydantic BaseModel class defining output structure

        Returns:
            Instance of schema populated with LLM response

        Raises:
            Exception: If generation fails or output doesn't match schema
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """
        Check if provider is available and configured.

        Returns:
            True if provider can be used, False otherwise
        """
        pass

    @abstractmethod
    def get_model_info(self) -> Dict[str, Any]:
        """
        Get metadata about the provider and model.

        Returns:
            Dictionary with provider, model, and configuration info
        """
        pass


class OllamaProvider(LLMProvider):
    """
    Ollama provider using local models.

    Requires Ollama service running at base_url.
    Uses Outlines for structured generation.
    """

    def __init__(
        self,
        model: str = "llama3.1:8b",
        base_url: str = "http://localhost:11434"
    ):
        """
        Initialize Ollama provider.

        Args:
            model: Ollama model name (e.g., "llama3.1:8b")
            base_url: Ollama service URL
        """
        self.model = model
        self.base_url = base_url
        self._client = None
        self._model_instance = None

    def is_available(self) -> bool:
        """Check if Ollama service is running."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=2)
            return response.status_code == 200
        except Exception as e:
            logger.debug(f"Ollama not available: {e}")
            return False

    def get_model_info(self) -> Dict[str, Any]:
        """Get Ollama provider metadata."""
        return {
            "provider": "ollama",
            "model": self.model,
            "base_url": self.base_url
        }

    def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> BaseModel:
        """
        Generate structured output using Ollama + Outlines.

        Args:
            prompt: Input prompt
            schema: Pydantic schema for output

        Returns:
            Populated schema instance

        Raises:
            Exception: If Ollama unavailable or generation fails
        """
        if not self.is_available():
            raise RuntimeError(f"Ollama not available at {self.base_url}")

        try:
            # Initialize Ollama client and model
            if self._client is None:
                self._client = OllamaClient(host=self.base_url)

            if self._model_instance is None:
                self._model_instance = outlines.Ollama(
                    client=self._client,
                    model_name=self.model
                )

            # Create generator with JSON schema output type
            schema_type = outlines.json_schema(schema)
            generator = outlines.Generator(
                self._model_instance,
                output_type=schema_type
            )

            # Generate structured output (returns JSON string)
            result_json = generator(prompt)

            # Parse JSON and create Pydantic instance
            result_dict = json.loads(result_json)
            return schema(**result_dict)

        except Exception as e:
            logger.error(f"Ollama generation failed: {e}")
            raise


class OpenAIProvider(LLMProvider):
    """
    OpenAI provider using GPT models.

    Requires OPENAI_API_KEY environment variable or explicit api_key.
    Uses Outlines for structured generation.
    """

    def __init__(
        self,
        model: str = "gpt-4",
        api_key: Optional[str] = None
    ):
        """
        Initialize OpenAI provider.

        Args:
            model: OpenAI model name (e.g., "gpt-4", "gpt-3.5-turbo")
            api_key: OpenAI API key (uses OPENAI_API_KEY env if not provided)
        """
        self.model = model
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self._client = None
        self._model_instance = None

    def is_available(self) -> bool:
        """Check if OpenAI API key is configured and openai package available."""
        return (OPENAI_AVAILABLE and
                self.api_key is not None and
                len(self.api_key) > 0)

    def get_model_info(self) -> Dict[str, Any]:
        """Get OpenAI provider metadata."""
        return {
            "provider": "openai",
            "model": self.model,
            "api_key_configured": self.api_key is not None
        }

    def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> BaseModel:
        """
        Generate structured output using OpenAI + Outlines.

        Args:
            prompt: Input prompt
            schema: Pydantic schema for output

        Returns:
            Populated schema instance

        Raises:
            Exception: If API key missing or generation fails
        """
        if not self.is_available():
            if not OPENAI_AVAILABLE:
                raise RuntimeError("openai package not installed. Install with: pip install openai")
            raise RuntimeError("OpenAI API key not configured")

        try:
            # Initialize OpenAI client and model
            if self._client is None:
                self._client = OpenAIClient(api_key=self.api_key)

            if self._model_instance is None:
                self._model_instance = outlines.OpenAI(
                    client=self._client,
                    model_name=self.model
                )

            # Create generator with JSON schema output type
            schema_type = outlines.json_schema(schema)
            generator = outlines.Generator(
                self._model_instance,
                output_type=schema_type
            )

            # Generate structured output (returns JSON string)
            result_json = generator(prompt)

            # Parse JSON and create Pydantic instance
            result_dict = json.loads(result_json)
            return schema(**result_dict)

        except Exception as e:
            logger.error(f"OpenAI generation failed: {e}")
            raise


class AnthropicProvider(LLMProvider):
    """
    Anthropic provider using Claude models.

    Requires ANTHROPIC_API_KEY environment variable or explicit api_key.
    """

    def __init__(
        self,
        model: str = "claude-3-5-sonnet-20241022",
        api_key: Optional[str] = None
    ):
        """
        Initialize Anthropic provider.

        Args:
            model: Claude model name
            api_key: Anthropic API key (uses ANTHROPIC_API_KEY env if not provided)
        """
        self.model = model
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")

    def is_available(self) -> bool:
        """Check if Anthropic API key is configured."""
        return self.api_key is not None and len(self.api_key) > 0

    def get_model_info(self) -> Dict[str, Any]:
        """Get Anthropic provider metadata."""
        return {
            "provider": "anthropic",
            "model": self.model,
            "api_key_configured": self.api_key is not None
        }

    def generate_structured(self, prompt: str, schema: Type[BaseModel]) -> BaseModel:
        """
        Generate structured output using Anthropic API.

        Note: Anthropic support in Outlines may be limited.
        This is a placeholder for future implementation.

        Args:
            prompt: Input prompt
            schema: Pydantic schema for output

        Returns:
            Populated schema instance

        Raises:
            NotImplementedError: Full Anthropic support pending
        """
        # TODO: Implement Anthropic structured generation when Outlines supports it
        # For now, this would require manual JSON parsing and validation
        raise NotImplementedError(
            "Anthropic structured generation not yet implemented. "
            "Use Ollama or OpenAI providers instead."
        )


class LLMProviderFactory:
    """
    Factory for creating and auto-detecting LLM providers.

    Implements fallback chain: Ollama → OpenAI → Anthropic
    """

    @staticmethod
    def detect_available_providers() -> List[str]:
        """
        Detect which providers are currently available.

        Returns:
            List of available provider names
        """
        available = []

        # Check Ollama
        if OllamaProvider().is_available():
            available.append("ollama")

        # Check OpenAI
        if OpenAIProvider().is_available():
            available.append("openai")

        # Check Anthropic
        if AnthropicProvider().is_available():
            available.append("anthropic")

        return available

    @staticmethod
    def get_provider(
        provider_name: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs
    ) -> LLMProvider:
        """
        Get an LLM provider instance.

        Args:
            provider_name: Explicit provider ("ollama", "openai", "anthropic")
                          If None, auto-detect best available
            model: Model name (uses provider default if not specified)
            **kwargs: Additional provider-specific arguments

        Returns:
            Configured LLMProvider instance

        Raises:
            ValueError: If invalid provider_name specified
            RuntimeError: If no providers available
        """
        # Explicit provider requested
        if provider_name:
            provider_name = provider_name.lower()

            if provider_name == "ollama":
                return OllamaProvider(model=model or "llama3.1:8b", **kwargs)
            elif provider_name == "openai":
                return OpenAIProvider(model=model or "gpt-4", **kwargs)
            elif provider_name == "anthropic":
                return AnthropicProvider(
                    model=model or "claude-3-5-sonnet-20241022",
                    **kwargs
                )
            else:
                raise ValueError(f"Unknown provider: {provider_name}")

        # Auto-detect best available provider
        available = LLMProviderFactory.detect_available_providers()

        if not available:
            raise RuntimeError(
                "No LLM providers available. "
                "Start Ollama service or configure API keys."
            )

        # Return first available in priority order
        if "ollama" in available:
            logger.info("Auto-detected Ollama provider")
            return OllamaProvider(model=model or "llama3.1:8b")
        elif "openai" in available:
            logger.info("Auto-detected OpenAI provider")
            return OpenAIProvider(model=model or "gpt-4")
        elif "anthropic" in available:
            logger.info("Auto-detected Anthropic provider")
            return AnthropicProvider(model=model or "claude-3-5-sonnet-20241022")

        # Should never reach here given available check above
        raise RuntimeError("Provider detection failed")
