from bist_shared.exceptions import (
    AppError,
    ConflictError,
    ForbiddenError,
    InternalError,
    NotFoundError,
    RateLimitedError,
    ServiceUnavailableError,
    UnauthorizedError,
    ValidationAppError,
)


def test_app_error_to_dict() -> None:
    err = AppError("bir hata", detail={"x": 1})
    assert err.to_dict() == {
        "error_code": "INTERNAL_ERROR",
        "message": "bir hata",
        "detail": {"x": 1},
    }


def test_app_error_str_is_message() -> None:
    err = AppError("mesaj")
    assert str(err) == "mesaj"


def test_not_found_error_with_resource_and_identifier() -> None:
    err = NotFoundError(resource="Hisse", identifier="THYAO")
    assert err.status_code == 404
    assert err.error_code == "NOT_FOUND"
    assert err.message == "Hisse bulunamadı (id: THYAO)."


def test_not_found_error_with_resource_only() -> None:
    err = NotFoundError(resource="Kullanıcı")
    assert err.message == "Kullanıcı bulunamadı."


def test_not_found_error_default_message() -> None:
    err = NotFoundError()
    assert err.message == "Kayıt bulunamadı."


def test_not_found_error_explicit_message_overrides() -> None:
    err = NotFoundError("özel mesaj", resource="Hisse")
    assert err.message == "özel mesaj"


def test_validation_error_defaults() -> None:
    err = ValidationAppError()
    assert err.status_code == 422
    assert err.error_code == "VALIDATION_ERROR"


def test_all_error_status_codes_and_codes() -> None:
    cases = [
        (UnauthorizedError(), 401, "UNAUTHORIZED"),
        (ForbiddenError(), 403, "FORBIDDEN"),
        (ConflictError(), 409, "CONFLICT"),
        (RateLimitedError(), 429, "RATE_LIMITED"),
        (ServiceUnavailableError(), 503, "SERVICE_UNAVAILABLE"),
        (InternalError(), 500, "INTERNAL_ERROR"),
    ]
    for error, expected_status, expected_code in cases:
        assert error.status_code == expected_status
        assert error.error_code == expected_code


def test_app_error_is_exception_subclass() -> None:
    assert issubclass(NotFoundError, AppError)
    assert issubclass(AppError, Exception)
