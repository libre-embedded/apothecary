"""
A module implementing automation for recording sub-clips from raw recordings.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.obs.clips import ObsClips


async def process(app: AppInfo) -> int:
    """Generate multiple graphical assets."""

    clips = list(app.search_structs(ObsClips))[0]

    # can remove if runtimepy change gets merged
    await clips.async_init_env()

    # start on first source, have a button to go forward and backward

    # start with just one scene, ensure GUI buttons exist for
    # pause + un-pause, pan etc (speed possible?)

    # Wait for stop button press.
    await clips.exit.wait()

    return 0
