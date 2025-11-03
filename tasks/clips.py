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
    print(clips)

    # await clips.exit.wait()

    # should be able to drop into an app cli shell from here

    # start on first source, have a button to go forward and backward

    # start with just one scene, ensure GUI buttons exist for
    # pause + un-pause, pan etc (speed possible?)

    # need a basic "stop button" app GUI, make a struct for this?

    return 0
