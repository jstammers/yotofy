"""Typed exceptions for Yoto API interactions."""


class YotoError(Exception):
    """Base exception for all Yoto errors."""


class YotoAuthError(YotoError):
    """Raised when authentication fails or tokens are missing/expired."""


class YotoUploadError(YotoError):
    """Raised when an audio upload or transcoding step fails."""


class YotoTranscodeTimeout(YotoUploadError):
    """Raised when polling for transcoding completion times out."""


class YotoAPIError(YotoError):
    """Raised when the Yoto REST API returns an unexpected error response."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        super().__init__(f"Yoto API {status_code}: {message}")
