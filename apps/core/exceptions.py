import logging

from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler

errors_logger = logging.getLogger("ku.errors")

_GENERIC_MESSAGES = {
    status.HTTP_400_BAD_REQUEST: "Unable to process your request",
    status.HTTP_401_UNAUTHORIZED: "Authentication is required",
    status.HTTP_403_FORBIDDEN: "You do not have permission to perform this action",
    status.HTTP_404_NOT_FOUND: "The requested resource was not found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "Method not allowed",
    status.HTTP_429_TOO_MANY_REQUESTS: "Too many requests. Please slow down and try again",
}


def _flatten(detail, field: str = "non_field_errors") -> list[dict]:
    """Turn DRF error detail (str, list or nested dict) into [{field, detail}, ...]."""
    if isinstance(detail, dict):
        out = []
        for key, value in detail.items():
            out.extend(_flatten(value, str(key)))
        return out
    if isinstance(detail, list):
        out = []
        for item in detail:
            out.extend(_flatten(item, field))
        return out
    item = {"field": field, "detail": str(detail)}
    code = getattr(detail, "code", None)
    if code:
        item["code"] = code
    return [item]


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is None:
        # Unhandled error: log details server-side, return a safe message to the client.
        errors_logger.exception("Unhandled API exception")
        return Response(
            {
                "success": False,
                "data": None,
                "message": "Something went wrong on our side. Please try again.",
                "errors": [],
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    errors = _flatten(response.data)
    public_message = getattr(exc, "public_message", None)
    if public_message:
        message = public_message
    elif isinstance(exc, ValidationError):
        message = _GENERIC_MESSAGES[status.HTTP_400_BAD_REQUEST]
    elif isinstance(exc, APIException) or response.status_code in _GENERIC_MESSAGES:
        message = _GENERIC_MESSAGES.get(response.status_code, "Unable to process your request")
    else:
        message = "Unable to process your request"

    response.data = {"success": False, "data": None, "message": message, "errors": errors}
    if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
        wait = getattr(exc, "wait", None)
        retry_after = int(wait) + 1 if isinstance(wait, (int, float)) else 5
        response["Retry-After"] = str(retry_after)
        response.data["message"] = "High traffic right now. Retrying automatically in a few seconds..."
        response.data["data"] = {"retry_after": retry_after}
    return response
