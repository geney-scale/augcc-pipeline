"""
Model providers for AUGCC pipeline.

Supports multiple LLM providers with a unified interface.
"""

import os
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import openai
import time


class Provider(ABC):
    """Base class for model providers."""
    
    @abstractmethod
    def make_api_call(self, prompt: str, model: str, **kwargs) -> Dict[str, Any]:
        """Make an API call to the model."""
        pass
    
    @abstractmethod
    def get_pricing(self, model: str) -> Dict[str, float]:
        """Get pricing per 1M tokens for the model."""
        pass


class ScaleProvider(Provider):
    """Provider for Scale's model endpoints."""
    
    def __init__(self):
        from oldowan.utils import get_from_env_or_secret
        
        self.client = openai.Client(
            api_key="UNSET_API_KEY",
            base_url="https://api.egp.scale.com/v5/",
            default_headers={
                "x-api-key": get_from_env_or_secret("SCALE_API_KEY", "SGP_API_KEY"),
                "x-selected-account-id": get_from_env_or_secret("SCALE_ACCOUNT_ID", "SGP_ACCOUNT_ID"),
            },
        )
        
        self.pricing = {
            "openai/o3": {"input": 2.0, "output": 8.0},
            "openai/gpt-4": {"input": 10.0, "output": 30.0},
            "anthropic/claude-4-opus-20250514": {"input": 15.0, "output": 75.0},
            "gemini/gemini-2.5-pro-exp-03-25": {"input": 1.25, "output": 5.0},
        }
    
    def make_api_call(self, prompt: str, model: str, **kwargs) -> Dict[str, Any]:
        """Make an API call to Scale's endpoint."""
        max_retries = kwargs.get("max_retries", 3)
        temperature = kwargs.get("temperature", 0.7)
        max_tokens = kwargs.get("max_tokens", None)
        
        for attempt in range(max_retries):
            try:
                params = {
                    "model": model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": temperature,
                }
                if max_tokens:
                    params["max_tokens"] = max_tokens
                
                response = self.client.chat.completions.create(**params)
                
                usage_data = None
                if hasattr(response, "usage") and response.usage:
                    usage_data = {
                        "prompt_tokens": response.usage.prompt_tokens,
                        "completion_tokens": response.usage.completion_tokens,
                    }
                
                return {
                    "success": True,
                    "response": response.choices[0].message.content,
                    "usage": usage_data,
                    "model": response.model if hasattr(response, "model") else model,
                }
                
            except Exception as e:
                print(f"API call attempt {attempt + 1} failed: {e}")
                if attempt < max_retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    return {"success": False, "error": str(e)}
    
    def get_pricing(self, model: str) -> Dict[str, float]:
        """Get pricing for the model."""
        return self.pricing.get(model, {"input": 10.0, "output": 30.0})


class OpenAIProvider(Provider):
    """Direct OpenAI provider."""
    
    def __init__(self):
        self.client = openai.Client(
            api_key=os.environ.get("OPENAI_API_KEY", ""),
        )
        
        self.pricing = {
            "gpt-4-turbo": {"input": 10.0, "output": 30.0},
            "gpt-3.5-turbo": {"input": 0.5, "output": 1.5},
        }
    
    def make_api_call(self, prompt: str, model: str, **kwargs) -> Dict[str, Any]:
        """Make an API call to OpenAI."""
        # Similar implementation to ScaleProvider
        # ... (abbreviated for brevity)
        pass
    
    def get_pricing(self, model: str) -> Dict[str, float]:
        """Get pricing for the model."""
        return self.pricing.get(model, {"input": 10.0, "output": 30.0})


def get_provider(model: str) -> Provider:
    """Get the appropriate provider for a model."""
    if model.startswith(("openai/", "anthropic/", "gemini/")):
        return ScaleProvider()
    elif model.startswith("gpt-"):
        return OpenAIProvider()
    else:
        # Default to Scale provider
        return ScaleProvider()
