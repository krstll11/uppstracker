import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette import status

from app.core.rate_limit import rate_limit_handler

logger = logging.getLogger(__name__)


def _translate_validation_error(error: dict) -> tuple[str, str]:
    location = [str(part) for part in error.get("loc", ()) if part not in ("body", "query", "path")]
    field = ".".join(location)
    error_type = str(error.get("type", ""))
    raw_message = str(error.get("msg", "Некорректное значение"))

    if error_type == "missing":
        message = "Обязательное поле"
    elif error_type.startswith("string_too_short"):
        message = "Слишком короткое значение"
    elif error_type.startswith("string_too_long"):
        message = "Слишком длинное значение"
    elif error_type in ("value_error", "assertion_error"):
        message = raw_message.removeprefix("Value error, ").removeprefix("Assertion failed, ")
        if "email" in message.lower():
            message = "Некорректный email"
    elif error_type in ("greater_than_equal", "greater_than"):
        message = "Значение меньше допустимого"
    elif error_type in ("less_than_equal", "less_than"):
        message = "Значение больше допустимого"
    elif error_type in (
        "datetime_parsing",
        "datetime_from_date_parsing",
        "date_parsing",
        "date_from_datetime_parsing",
    ):
        message = "Некорректная дата или время"
    elif error_type in ("int_parsing", "int_type", "int_from_float"):
        message = "Ожидается целое число"
    elif error_type in ("decimal_parsing", "decimal_type", "float_parsing"):
        message = "Некорректное число"
    elif error_type in ("email_type", "value_error.email"):
        message = "Некорректный email"
    elif error_type == "literal_error":
        message = "Недопустимое значение"
    else:
        message = raw_message
    return field, message


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = []
    for error in exc.errors():
        field, message = _translate_validation_error(error)
        errors.append({"field": field, "message": message})
    detail = errors[0]["message"] if errors else "Проверьте корректность заполненных данных"
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": detail, "errors": errors},
    )


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Необработанная ошибка при обработке %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "Внутренняя ошибка сервера. Попробуйте позже."},
    )


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(RateLimitExceeded, rate_limit_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)
