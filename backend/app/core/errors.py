"""Formato común de errores del contrato: 422 y 503."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class InvalidInput(Exception):
    def __init__(self, code: str, field: str, detail: str):
        self.code, self.field, self.detail = code, field, detail


class DependencyUnavailable(Exception):
    """Una dependencia externa impide producir cualquier resultado útil."""

    def __init__(self, code: str, detail: str):
        self.code, self.detail = code, detail


def _invalid(code: str, field: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=422, content={"code": code, "field": field, "detail": detail})


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(InvalidInput)
    async def invalid_input(_: Request, exc: InvalidInput):
        return _invalid(exc.code, exc.field, exc.detail)

    @app.exception_handler(RequestValidationError)
    async def invalid_schema(_: Request, exc: RequestValidationError):
        error = exc.errors()[0]
        # loc empieza con "body" o "query"; se informa solo la ruta del campo
        field = ".".join(str(part) for part in error["loc"][1:])
        return _invalid("invalid_request", field, error["msg"])

    @app.exception_handler(DependencyUnavailable)
    async def unavailable(_: Request, exc: DependencyUnavailable):
        return JSONResponse(status_code=503, content={"code": exc.code, "detail": exc.detail})
