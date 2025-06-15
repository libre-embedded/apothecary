"""
A module implementing a WebSocket interface to OBS.

https://github.com/obsproject/obs-websocket (see docs/generated/protocol.md)
"""

# built-in
from json import loads

# third-party
from runtimepy.net.arbiter.websocket import WebsocketConnectionFactory
from runtimepy.net.websocket import WebsocketConnection


class ObsWebsocketConnection(WebsocketConnection):
    """A WebSocket interface for OBS."""

    default_auto_restart = True

    def init(self) -> None:
        """Initialize this instance."""

    async def async_init(self) -> bool:
        """A runtime initialization routine."""

        return True

    def disable_extra(self) -> None:
        """Additional tasks to perform when disabling."""

    async def process_text(self, data: str) -> bool:
        """Process a text frame."""

        print(loads(data))

        return True


class ObsWebsocket(WebsocketConnectionFactory[ObsWebsocketConnection]):
    """WebSocket null-connection factory."""

    kind = ObsWebsocketConnection
