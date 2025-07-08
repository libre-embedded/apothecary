"""
A module implementing developmental video-creation interfaces.
"""

# built-in
from pathlib import Path

# third-party
import cv2
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.svgen.config import SvgenConfig
from apothecary.video import video_writer


async def graphics(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    del app

    with SvgenConfig().ephemeral_cosmic_logo("16x9") as path:
        print(path)
        # invoke inkscape CLI to get png (ephemeral path)

    return 0


async def dev(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    del app

    base = Path("build", "svgen", "guild")

    frame1 = cv2.imread(  # pylint: disable=no-member
        str(base.joinpath("guild-16x9", "guild-16x9-1920x1080.png"))
    )
    frame2 = cv2.imread(  # pylint: disable=no-member
        str(
            base.joinpath(
                "guild-16x9-yellow", "guild-16x9-yellow-1920x1080.png"
            )
        )
    )

    with video_writer(Path("test")) as writer:
        for _ in range(5):
            for _ in range(60):
                writer.write(frame1)  # type: ignore
            for _ in range(60):
                writer.write(frame2)  # type: ignore

    return 0
