from http import HTTPStatus

from rest_framework.renderers import JSONRenderer


def is_envelope(data) -> bool:
    return isinstance(data, dict) and {"success", "data", "message", "errors"} <= data.keys()


class EnvelopeJSONRenderer(JSONRenderer):
    """Wrap every API response in {success, data, message, errors}."""

    def render(self, data, accepted_media_type=None, renderer_context=None):
        response = (renderer_context or {}).get("response")
        status_code = getattr(response, "status_code", 200)
        if status_code == 204 or is_envelope(data):
            return super().render(data, accepted_media_type, renderer_context)
        ok = status_code < 400
        if ok:
            message = getattr(response, "api_message", None) or "Request completed successfully"
        else:
            message = HTTPStatus(status_code).phrase
        envelope = {"success": ok, "data": data, "message": message, "errors": []}
        return super().render(envelope, accepted_media_type, renderer_context)
