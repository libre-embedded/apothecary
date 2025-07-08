"""
A module implementing video-related interfaces.
"""

# built-in
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

# third-party
import cv2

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
