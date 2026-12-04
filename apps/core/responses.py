from rest_framework.response import Response


def ok(data=None, message: str | None = None, status: int = 200) -> Response:
    """Success response; the renderer wraps it in the standard envelope."""
    response = Response(data, status=status)
    response.api_message = message
    return response
