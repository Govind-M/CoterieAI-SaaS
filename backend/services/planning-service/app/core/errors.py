from fastapi import Request
from fastapi.responses import JSONResponse


class ApiError(Exception):
    """A safe, expected API error returned in the shared response format."""

    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message


def success(
    data: object,
    message: str = "Request completed successfully.",
    meta: dict | None = None,
) -> dict:
    response = {
        "success": True,
        "message": message,
        "data": data,
    }

    if meta is not None:
        response["meta"] = meta

    return response


def error_body(code: str, message: str) -> dict:
    return {
        "success": False,
        "error": {
            "code": code,
            "message": message,
        },
    }


async def api_error_handler(_: Request, error: ApiError) -> JSONResponse:
    return JSONResponse(
        status_code=error.status_code,
        content=error_body(error.code, error.message),
    )
