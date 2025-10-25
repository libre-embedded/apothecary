"""
A module implementing interfaces for recording YouTube shorts.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo


async def healer_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""

    # need to make a half music border (doesn't exist yet)
    # need to make it so intro and outro always render in both variants

    # always record last 3 minutes, intro/outro animation should be same for
    # looping

    del app

    return 0


async def instrumental_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""

    del app

    return 0


async def vocals_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""

    del app

    return 0


async def dps_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""

    del app

    return 0
