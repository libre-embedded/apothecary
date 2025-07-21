"""
A module implementing OBS-related applications.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.obs import ObsWebsocketConnection


async def main(app: AppInfo) -> int:
    """Main OBS application entry."""

    for key in ("vaughn", "amber"):
        for conn in app.search(pattern=key, kind=ObsWebsocketConnection):
            ObsWebsocketConnection.register_handler(conn, key=key)

    return 0
