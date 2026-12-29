"""Domain errors mapped to HTTP responses by the API layer."""
from __future__ import annotations


class DataMindError(Exception):
    status_code = 400
    code = "datamind_error"

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(DataMindError):
    status_code = 404
    code = "not_found"


class ValidationError(DataMindError):
    status_code = 422
    code = "validation_error"


class ProviderNotConfigured(DataMindError):
    status_code = 409
    code = "provider_not_configured"


class ToolExecutionError(DataMindError):
    status_code = 400
    code = "tool_execution_error"
