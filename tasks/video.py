"""
A module implementing developmental video-creation interfaces.
"""

# built-in
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

# third-party
import cv2
from runtimepy.net.arbiter.info import AppInfo

# pylint: disable=no-member


@contextmanager
def video_writer(path: Path) -> Iterator[cv2.VideoWriter]:
    """Create a video writing interface as a managed context."""

    out = cv2.VideoWriter(
        str(path.with_suffix(".avi")),
        cv2.VideoWriter_fourcc(*"MJPG"),  # type: ignore
        60.0,
        (1920, 1080),
    )
    assert out.isOpened()
    try:
        yield out
    finally:
        out.release()


async def dev(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    del app

    base = Path("build", "svgen", "guild")

    frame1 = cv2.imread(
        str(base.joinpath("guild-16x9", "guild-16x9-1920x1080.png"))
    )
    frame2 = cv2.imread(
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
