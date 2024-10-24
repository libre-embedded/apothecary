"""
A module implementing runtimepy application interfaces.
"""

# built-in
from typing import Optional

from runtimepy.net.arbiter import AppInfo
from runtimepy.net.http.header import RequestHeader
from runtimepy.net.http.response import ResponseHeader
from runtimepy.net.server.app import APPS

# third-party
from svgen.element.html import Html


def iframe_dev(
    app: AppInfo,
    document: Html,
    request: RequestHeader,
    response: ResponseHeader,
    request_data: Optional[bytes],
) -> Html:
    """Create a landing page application"""

    del app
    del request
    del response
    del request_data

    return document


APPS["iframe_dev"] = iframe_dev


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    del app

    return 0
