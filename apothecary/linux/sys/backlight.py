"""
A module implementing interfaces related to backlight controllers for Linux.
"""

# third-party
from runtimepy.channel.environment import ChannelEnvironment
from runtimepy.primitives import Uint8
from runtimepy.ui.controls import make_slider
from vcorelib.logging import LoggerType

# internal
from apothecary.linux.sys.instance import SysClass


class Backlight(SysClass):
    """A class for Linux backlight devices."""

    sys_path = SysClass.sys_path + ["backlight"]

    async def init_env(self, env: ChannelEnvironment) -> None:
        """Initialize a channel environment for backlight control."""

        with env.names_pushed("ctl", self.path.name):
            # Setup 'bl_power'.
            # name = "bl_power"
            # prim = Bool(value=await self.read_bool(name))
            # env.bool_channel(name, kind=prim, commandable=True)
            #
            # def bl_power_handler(_: bool, curr: bool) -> None:
            #     """Handle setting the 'bl_power' attribute."""
            #     self.write_bool(curr, name)
            #
            # prim.register_callback(bl_power_handler)

            # Setup 'brightness'.
            name = "brightness"
            brightness = Uint8(value=await self.read_int(name))

            max_val = await self.read_int("max_brightness")

            env.int_channel(
                name,
                kind=brightness,
                commandable=True,
                controls=make_slider(1, max_val, max_val - 1),
            )

            def brightness_handler(_: int, curr: int) -> None:
                """Handle setting the 'brightness' attribute."""
                self.write_int(curr, name)

            brightness.register_callback(brightness_handler)


async def setup_backlight_controllers(
    logger: LoggerType, env: ChannelEnvironment
) -> None:
    """Check for backlight devices."""

    for inst in Backlight.instances(logger):
        await inst.init_env(env)
