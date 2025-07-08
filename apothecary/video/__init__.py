"""
A module implementing video-related interfaces.
"""

# built-in
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

# third-party
import cv2
from vcorelib.logging import LoggerType

# pylint: disable=no-member


@contextmanager
def video_writer(path: Path, logger: LoggerType) -> Iterator[cv2.VideoWriter]:
    """Create a video writing interface as a managed context."""

    # str(path.with_suffix(".avi")),
    # cv2.VideoWriter_fourcc(*"MJPG"),  # type: ignore

    out = cv2.VideoWriter(
        str(path.with_suffix(".webm")),
        # some warning/error printed for this setting but doesn't seem to
        # matter?
        cv2.VideoWriter_fourcc(*"VP09"),  # type: ignore
        60.0,
        (1920, 1080),
    )
    logger.info("VideoWriter backend: %s.", out.getBackendName())
    assert out.isOpened()
    try:
        yield out
    finally:
        out.release()
