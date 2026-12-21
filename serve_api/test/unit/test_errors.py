"""The status an error is answered with (#67)."""
import email.message
from urllib.error import HTTPError, URLError

import pytest

from ...src.utils.errors import ApiError, MissingApiKey, NotFound, SourceFailed, http_status_of


@pytest.mark.parametrize("error, status", [
    (NotFound("no such rule set"), 404),
    (MissingApiKey("no key"), 401),
    (SourceFailed("unreadable answer"), 502),
    (ApiError("anything"), 500),
    (ApiError("anything", 418), 418),
    (HTTPError("https://source.example/", 500, "Internal Server Error", email.message.Message(), None), 502),
    (URLError("connection refused"), 502),
    (URLError(TimeoutError("timed out")), 504),
    (TimeoutError("timed out"), 504),
    (KeyError("anything"), 500),
])
def test_the_status_of_an_error(error, status):
    assert http_status_of(error) == status


def test_the_status_is_read_from_the_attribute_not_the_class():
    # The method modules import utils.errors by another path than serve.py does,
    # so a class from there is not this ApiError.
    class OtherNotFound(Exception):
        http_status = 404

    assert http_status_of(OtherNotFound("no such rule set")) == 404
