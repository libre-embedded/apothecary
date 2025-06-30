"""
A module implementing a gamepad interface.
"""

# third-party
from runtimepy.net.arbiter.info import RuntimeStruct
from vcorelib.dict import GenericStrDict
from vcorelib.io.bus import BUS


class Gamepad(RuntimeStruct):
    """A struct implementing garbage-collection interfaces."""

    def init_env(self) -> None:
        """Initialize this sample environment."""

        async def ro_handler(payload: GenericStrDict) -> None:
            """Handle a bus message."""

            if "gamepad" in payload:
                self.logger.info("gamepad: %s", payload["gamepad"])

        BUS.register_ro("ui", ro_handler)

    def poll(self) -> None:
        """
        A method that other runtime entities can call to perform canonical
        updates to this struct's environment.
        """
