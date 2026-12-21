"""The errors the API answers with an HTTP status other than 200 (#67).

The body of an error answer stays what it was; only the status changes:

- 404 for an id that no method recognises, or a rule path that matches no rule;
- 400 for a request the API does not support, such as a version part of a
  rule set id that is neither a number nor latest;
- 401 for a method that needs an x-api-key header, called without one;
- 502 when the source fails, cannot be reached, or answers with something the
  method cannot read;
- 504 when the source times out;
- 500 for any other error.

The method modules import this file as utils.errors and serve.py as
.utils.errors, so the classes can exist twice. The status is therefore read
from the http_status attribute, never from the class.
"""
from urllib.error import URLError


class ApiError(Exception):
    """An error answered with http_status."""

    http_status = 500

    def __init__(self, message, http_status=None):
        super().__init__(message)
        if http_status is not None:
            self.http_status = http_status


class BadRequest(ApiError):
    http_status = 400


class CannotAnswer(BadRequest):
    """A register cannot answer this request, for the reason given (#80).

    /organisations and /services leave such a register out of an aggregated answer,
    naming it and the reason, and answer 400 when it was the register asked for.
    Recognised by is_cannot_answer, like the status: the class can exist twice.
    """

    cannot_answer = True


def is_cannot_answer(error: BaseException) -> bool:
    return getattr(error, "cannot_answer", False) is True


class NotFound(ApiError):
    http_status = 404


class MissingApiKey(ApiError):
    http_status = 401


class SourceFailed(ApiError):
    http_status = 502


def http_status_of(error: BaseException) -> int:
    """The status an error is answered with."""
    status = getattr(error, "http_status", None)
    if isinstance(status, int):
        return status
    if isinstance(error, TimeoutError):
        return 504
    if isinstance(error, URLError):
        # HTTPError is a URLError too: the source answered with an error status.
        return 504 if isinstance(error.reason, TimeoutError) else 502
    return 500
