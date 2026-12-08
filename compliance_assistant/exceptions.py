"""Application-specific exception hierarchy.

Services raise these so the UI can show friendly messages without leaking
stack traces, while logs keep the technical detail.
"""


class ComplianceAppError(Exception):
    """Base class for all expected application errors."""


class ValidationError(ComplianceAppError, ValueError):
    """User input failed validation. The message is safe to show to users."""


class NotFoundError(ComplianceAppError, LookupError):
    """A requested record does not exist."""


class StorageError(ComplianceAppError):
    """A database or file-system operation failed."""


class AIServiceError(ComplianceAppError):
    """The generative AI provider is unavailable or returned an error."""


class VoiceServiceError(ComplianceAppError):
    """Speech-to-text or text-to-speech failed."""
