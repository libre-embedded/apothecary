"""
A module implementing waveform graphic interfaces.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    del app

    # do L/R 800x800 paths animations
    # need an impl for getting passed the raw sample data (new strategy)

    return 0
