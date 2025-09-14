"""
A module implementing SVG development interfaces.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    print(app)

    return 0
