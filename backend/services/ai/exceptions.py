class AIProviderError(Exception):
    """Base error for AI provider failures."""


class TransientAIError(AIProviderError):
    """Retryable error (rate limit, timeout, network blip, 5xx)."""


class InvalidAIResponseError(AIProviderError):
    """Non-retryable or exhausted malformed JSON/schema error."""
