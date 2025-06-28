"""
A module implementing a gamepad interface.
"""

# third-party
from runtimepy.net.arbiter.info import RuntimeStruct


class Gamepad(RuntimeStruct):
    """A struct implementing garbage-collection interfaces."""

    def init_env(self) -> None:
        """Initialize this sample environment."""

        # need to build async message bus and hook one up to AppInfo
        # vcorelib#176
        # self.app

    def poll(self) -> None:
        """
        A method that other runtime entities can call to perform canonical
        updates to this struct's environment.
        """
