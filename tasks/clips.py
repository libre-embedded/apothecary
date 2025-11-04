"""
A module implementing automation for recording sub-clips from raw recordings.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.obs.clips import ObsClips


async def viewer(app: AppInfo) -> int:
    """Generate multiple graphical assets."""

    # Wait for stop button press.
    clips = list(app.search_structs(ObsClips))[0]
    await clips.async_init_env()  # libre-embedded/runtimepy/pull/340
    await clips.exit.wait()

    return 0
