"""Custom exception types for provider conversion errors."""

from __future__ import annotations


class ConfigurationError(Exception):
    """Raised when the user configuration file is invalid."""


class ConversionError(Exception):
    """Base exception for conversion failures."""


class QuotaExceededError(ConversionError):
    """Raised when a provider has exhausted its monthly quota."""


class RateLimitError(ConversionError):
    """Raised when a provider rate limit is hit."""


class ProviderUnavailableError(ConversionError):
    """Raised when a provider is temporarily unavailable."""


class NoProviderConfiguredError(ConversionError):
    """Raised when no providers are configured with credentials."""


class ProviderNotConfiguredError(ConversionError):
    """Raised when a specific provider lacks configuration."""


class AllProvidersFailedError(ConversionError):
    """Raised when all providers fail conversion."""


class InvalidFormatError(ConversionError):
    """Raised when an input file format is unsupported."""


class FileTooLargeError(ConversionError):
    """Raised when an input file exceeds provider limits."""


class AuthenticationError(ConversionError):
    """Raised when authentication with a provider fails."""
