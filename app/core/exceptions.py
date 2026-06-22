"""Custom application exceptions."""

from typing import Any


class AppException(Exception):
    """Base application exception."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(message)


class DocumentNotFoundError(AppException):
    def __init__(self, document_id: str) -> None:
        super().__init__(
            message=f"Document not found: {document_id}",
            status_code=404,
            details={"document_id": document_id},
        )


class DocumentValidationError(AppException):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message=message, status_code=400, details=details)


class DuplicateDocumentError(AppException):
    def __init__(self, file_hash: str) -> None:
        super().__init__(
            message="Duplicate document detected",
            status_code=409,
            details={"file_hash": file_hash},
        )


class ProcessingError(AppException):
    def __init__(self, message: str, document_id: str | None = None) -> None:
        super().__init__(
            message=message,
            status_code=422,
            details={"document_id": document_id} if document_id else {},
        )


class SearchError(AppException):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=502)


class LLMError(AppException):
    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=502)


class AuthenticationError(AppException):
    def __init__(self, message: str = "Authentication failed") -> None:
        super().__init__(message=message, status_code=401)


class AuthorizationError(AppException):
    def __init__(self, message: str = "Insufficient permissions") -> None:
        super().__init__(message=message, status_code=403)


class RateLimitError(AppException):
    def __init__(self) -> None:
        super().__init__(message="Rate limit exceeded", status_code=429)
