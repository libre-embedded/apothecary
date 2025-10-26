"""
A module implementing interfaces for recording YouTube shorts.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.obs.settings import VideoType
from tasks.obs import obs_film


async def healer_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""

    async with obs_film(app, kind=VideoType.HALF_SHORT) as (
        film,
        asset_prefix,
    ):
        # Handle output settings.
        del asset_prefix
        print(film.output_settings)

        # set canvas: 960x1080
        # set recording dir to shorts subdir in proj

        # create scene

        # main video source (needs crop)
        # game audio border
        # music border
        # game audio logo
        # music logo
        # healthbar

        # intro/outro

        # always record last 3 minutes, intro/outro animation should be same
        # for looping

        # record then auto-scale to 4k with ffmpeg

    del app

    return 0


async def dps_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""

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
