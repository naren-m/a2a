#!/usr/bin/env python3
"""
Test suite for LLM provider abstraction layer.
"""

import pytest
from unittest.mock import Mock, patch
from pydantic import BaseModel, Field
from llm_providers import (
    LLMProvider,
    OllamaProvider,
    OpenAIProvider,
    AnthropicProvider,
    LLMProviderFactory
)
from llm_schemas import RootCauseHypothesis


class SimpleTestSchema(BaseModel):
    """Simple schema for testing."""
    message: str = Field(..., min_length=5)
    confidence: float = Field(..., ge=0, le=100)


def test_ollama_provider_initialization():
    """Test OllamaProvider initialization with custom config."""
    provider = OllamaProvider(
        model="llama3.1:8b",
        base_url="http://localhost:11434"
    )
    assert provider.model == "llama3.1:8b"
    assert provider.base_url == "http://localhost:11434"


@patch('llm_providers.requests.get')
def test_ollama_provider_is_available_success(mock_get):
    """Test is_available returns True when Ollama is running."""
    mock_response = Mock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"status": "Ollama is running"}
    mock_get.return_value = mock_response

    provider = OllamaProvider()
    assert provider.is_available() is True


@patch('llm_providers.requests.get')
def test_ollama_provider_is_available_failure(mock_get):
    """Test is_available returns False when Ollama is not running."""
    mock_get.side_effect = Exception("Connection refused")

    provider = OllamaProvider()
    assert provider.is_available() is False


def test_ollama_provider_get_model_info():
    """Test get_model_info returns correct metadata."""
    provider = OllamaProvider(model="llama3.1:8b")
    info = provider.get_model_info()

    assert info["provider"] == "ollama"
    assert info["model"] == "llama3.1:8b"
    assert "base_url" in info


@patch('llm_providers.outlines.Generator')
@patch('llm_providers.outlines.json_schema')
@patch('llm_providers.outlines.Ollama')
@patch('llm_providers.OllamaClient')
def test_ollama_provider_generate_structured(mock_client_class, mock_ollama_class, mock_json_schema, mock_generator_class):
    """Test generate_structured creates valid Pydantic output."""
    # Mock the client
    mock_client = Mock()
    mock_client_class.return_value = mock_client

    # Mock the Ollama model
    mock_model = Mock()
    mock_ollama_class.return_value = mock_model

    # Mock json_schema
    mock_schema_type = Mock()
    mock_json_schema.return_value = mock_schema_type

    # Mock the generator to return JSON string
    mock_generator = Mock()
    mock_generator.return_value = '{"message": "Test message response", "confidence": 85.5}'
    mock_generator_class.return_value = mock_generator

    provider = OllamaProvider()
    prompt = "Generate a test response"
    result = provider.generate_structured(prompt, SimpleTestSchema)

    # Verify Ollama client/model creation
    mock_client_class.assert_called_once()
    mock_ollama_class.assert_called_once_with(client=mock_client, model_name="llama3.1:8b")

    # Verify Generator creation
    mock_json_schema.assert_called_once_with(SimpleTestSchema)
    mock_generator_class.assert_called_once_with(mock_model, output_type=mock_schema_type)

    # Verify result is valid Pydantic model
    assert isinstance(result, SimpleTestSchema)
    assert result.message == "Test message response"
    assert result.confidence == 85.5


def test_openai_provider_initialization():
    """Test OpenAIProvider initialization."""
    provider = OpenAIProvider(model="gpt-4", api_key="test-key")
    assert provider.model == "gpt-4"
    assert provider.api_key == "test-key"


@patch('llm_providers.os.getenv')
def test_openai_provider_api_key_from_env(mock_getenv):
    """Test OpenAIProvider gets API key from environment."""
    mock_getenv.return_value = "env-api-key"

    provider = OpenAIProvider()
    assert provider.api_key == "env-api-key"
    mock_getenv.assert_called_with("OPENAI_API_KEY")


@patch('llm_providers.OPENAI_AVAILABLE', True)
def test_openai_provider_is_available_with_key():
    """Test is_available returns True when API key is set."""
    provider = OpenAIProvider(api_key="test-key")
    assert provider.is_available() is True


def test_openai_provider_is_available_without_key():
    """Test is_available returns False when API key is missing."""
    with patch('llm_providers.os.getenv', return_value=None):
        provider = OpenAIProvider()
        assert provider.is_available() is False


def test_anthropic_provider_initialization():
    """Test AnthropicProvider initialization."""
    provider = AnthropicProvider(model="claude-3-5-sonnet-20241022", api_key="test-key")
    assert provider.model == "claude-3-5-sonnet-20241022"
    assert provider.api_key == "test-key"


def test_factory_detect_available_providers():
    """Test factory detects available providers."""
    with patch.object(OllamaProvider, 'is_available', return_value=True), \
         patch.object(OpenAIProvider, 'is_available', return_value=False), \
         patch.object(AnthropicProvider, 'is_available', return_value=False):

        available = LLMProviderFactory.detect_available_providers()
        assert "ollama" in available
        assert "openai" not in available
        assert "anthropic" not in available


def test_factory_get_provider_explicit():
    """Test factory returns requested provider explicitly."""
    provider = LLMProviderFactory.get_provider(
        provider_name="ollama",
        model="llama3.1:8b"
    )
    assert isinstance(provider, OllamaProvider)
    assert provider.model == "llama3.1:8b"


def test_factory_get_provider_auto_detect():
    """Test factory auto-detects best available provider."""
    with patch.object(OllamaProvider, 'is_available', return_value=True):
        provider = LLMProviderFactory.get_provider()
        assert isinstance(provider, OllamaProvider)


def test_factory_get_provider_fallback_chain():
    """Test factory follows fallback chain when primary unavailable."""
    with patch.object(OllamaProvider, 'is_available', return_value=False), \
         patch.object(OpenAIProvider, 'is_available', return_value=True):

        provider = LLMProviderFactory.get_provider()
        assert isinstance(provider, OpenAIProvider)


def test_factory_get_provider_none_available():
    """Test factory raises error when no providers available."""
    with patch.object(OllamaProvider, 'is_available', return_value=False), \
         patch.object(OpenAIProvider, 'is_available', return_value=False), \
         patch.object(AnthropicProvider, 'is_available', return_value=False):

        with pytest.raises(RuntimeError) as exc_info:
            LLMProviderFactory.get_provider()
        assert "No LLM providers available" in str(exc_info.value)


def test_factory_get_provider_invalid_name():
    """Test factory raises error for invalid provider name."""
    with pytest.raises(ValueError) as exc_info:
        LLMProviderFactory.get_provider(provider_name="invalid")
    assert "Unknown provider" in str(exc_info.value)
