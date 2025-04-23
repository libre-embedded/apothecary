"""
A module implementing interfaces related to on-screen keyboards for Linux.
"""

# built-in
from os import kill
from signal import Signals
import subprocess

# third-party
from runtimepy.channel.environment import ChannelEnvironment
from runtimepy.primitives import Bool
from vcorelib.logging import LoggerType

# internal
from apothecary.linux.pid import pgrep

SQUEEKBOARD_ARGS = [
    "/usr/bin/busctl",
    "call",
    "--machine=libre@.host",
    "--user",
    "sm.puri.OSK0",
    "/sm/puri/OSK0",
    "sm.puri.OSK0",
    "SetVisible",
    "b",
]


async def setup_keyboard_toggle(
    logger: LoggerType, env: ChannelEnvironment, wvkbd: str = "wvkbd"
) -> None:
    """Set up on-screen keyboard toggling for wvkbd."""

    with env.names_pushed("ctl"):
        prim = Bool()

        pid = await pgrep(logger, wvkbd)
        if pid:
            env.bool_channel("keyboard", kind=prim, commandable=True)

            def wvkbd_handler(_: bool, curr: bool) -> None:
                """Handle sending the keyboard-toggle signal."""
                assert pid is not None
                kill(pid, Signals["SIGUSR2" if curr else "SIGUSR1"])

            prim.register_callback(wvkbd_handler)
            logger.info("Registered '%s' on-screen keyboard handler.", wvkbd)
            return

        # https://github.com/raspberrypi-ui/squeekboard/issues/9
        if await pgrep(logger, "squeekboard"):
            env.bool_channel("keyboard", kind=prim, commandable=True)

            def squeekboard_handler(_: bool, curr: bool) -> None:
                """Handle sending the keyboard-toggle signal."""

                subprocess.run(
                    SQUEEKBOARD_ARGS + [str(curr).lower()], check=False
                )

            prim.register_callback(squeekboard_handler)
            logger.info("Registered 'squeekboard' on-screen keyboard handler.")
