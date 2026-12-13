"""Domain exceptions and uniform HTTP error responses."""

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppException(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        code: str = "bad_request",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.details = details


class AuthenticationError(AppException):
    def __init__(self, message: str = "Authentication required", code: str = "authentication_failed") -> None:
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED, code=code)


class AuthorizationError(AppException):
    def __init__(self, message: str = "You do not have permission to perform this action", code: str = "forbidden") -> None:
        super().__init__(message, status_code=status.HTTP_403_FORBIDDEN, code=code)


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found", code: str = "not_found") -> None:
        super().__init__(message, status_code=status.HTTP_404_NOT_FOUND, code=code)


class ConflictError(AppException):
    def __init__(self, message: str = "Resource conflict", code: str = "conflict") -> None:
        super().__init__(message, status_code=status.HTTP_409_CONFLICT, code=code)


class RateLimitError(AppException):
    def __init__(self, message: str = "Too many requests. Please try again later.", code: str = "rate_limited") -> None:
        super().__init__(message, status_code=status.HTTP_429_TOO_MANY_REQUESTS, code=code)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)
    async def handle_app_exception(_request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Input validation failed",
                    "details": jsonable_encoder(exc.errors()),
                }
            },
        )
