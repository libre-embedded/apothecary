"""
A module implementing an interface for parsing /proc/meminfo.

https://man7.org/linux/man-pages/man5/proc_meminfo.5.html
"""

# third-party
from runtimepy.channel.environment import ChannelEnvironment
from runtimepy.primitives import Float
from vcorelib.logging import LoggerType

# internal
from apothecary.linux.proc.file import ProcFile


class Meminfo(ProcFile):
    """A class implementing an interface for /proc/meminfo."""

    percent: Float

    async def init_env(self, env: ChannelEnvironment) -> None:
        """Initialize a channel environment with this instance."""

        # Create channels.
        self.percent = Float()
        with env.names_pushed("mem"):
            env.float_channel("percent", self.percent)

    async def poll(self) -> None:
        """Poll this instance."""

        lines = (await self.lines())[:3]

        # 100(1 - (MemAvailable / MemTotal))
        self.percent.value = (
            1 - (int(lines[2].split()[1]) / int(lines[0].split()[1]))
        ) * 100


async def setup_meminfo(
    logger: LoggerType, env: ChannelEnvironment
) -> Meminfo:
    """Create an uptime instance."""

    result = Meminfo(logger, "meminfo")
    await result.init_env(env)
    return result
