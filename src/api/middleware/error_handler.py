from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from src.utils.logging import get_logger


logger = get_logger()


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    logger.error("Validation error", extra={
        "path": request.url.path,
        "method": request.method,
        "errors": exc.errors()
    })
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "Validation error",
            "details": exc.errors()
        }
    )


async def generic_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception", extra={
        "path": request.url.path,
        "method": request.method,
        "error": str(exc),
        "type": type(exc).__name__
    })
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal server error",
            "message": str(exc)
        }
    )


async def pydantic_validation_exception_handler(request: Request, exc: ValidationError):
    logger.error("Pydantic validation error", extra={
        "path": request.url.path,
        "method": request.method,
        "errors": exc.errors()
    })
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "Validation error",
            "details": exc.errors()
        }
    )
