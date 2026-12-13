import logging
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def custom_exception_handler(exc, context):
    """Return consistent JSON error payloads without leaking internal secrets."""
    response = exception_handler(exc, context)
    if response is not None:
        return Response(
            {
                "error": True,
                "status_code": response.status_code,
                "detail": response.data,
            },
            status=response.status_code,
        )

    logger.exception("Unhandled API exception in %s", context.get("view"))
    return Response(
        {
            "error": True,
            "status_code": 500,
            "detail": "An unexpected internal server error occurred.",
        },
        status=500,
    )
