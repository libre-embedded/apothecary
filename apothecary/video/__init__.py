"""
A module implementing video-related interfaces.
"""

# built-in
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator

# third-party
import cv2
import numpy as np
from vcorelib.logging import LoggerMixin, LoggerType

DEFAULT_PX_WIDTH = 1920
DEFAULT_PX_HEIGHT = 1080
DEFAULT_FPS = 60
VIDEO_SUFFIX = "-4k.avi"

# pylint: disable=no-member


class VideoWriterInterface(LoggerMixin):
    """A class implementing async interfaces for video writing."""

    def __init__(
        self, writer: cv2.VideoWriter, logger: LoggerType, path_str: str
    ) -> None:
        """Initialize this instance."""

        self.writer = writer
        self.images: dict[Path, Any] = {}
        self.path_str = path_str
        super().__init__(logger=logger)

    async def imread(self, path: Path) -> Any:
        """Read an image."""

        if path not in self.images:
            with self.log_time("imread %s", path):
                self.images[
                    path
                ] = await asyncio.get_running_loop().run_in_executor(
                    None, cv2.imread, str(path)
                )

        return self.images[path]

    async def write(self, data: bytes, flags: int = cv2.IMREAD_COLOR) -> None:
        """Write a image data."""

        loop = asyncio.get_running_loop()

        await loop.run_in_executor(
            None,
            self.writer.write,  # type: ignore
            await loop.run_in_executor(
                None, cv2.imdecode, np.frombuffer(data, dtype=np.uint8), flags
            ),
        )

    async def imwrite(self, path: Path) -> None:
        """Write an image (via path)."""

        await asyncio.get_running_loop().run_in_executor(
            None,
            self.writer.write,
            await self.imread(path),
        )


@asynccontextmanager
async def video_writer(
    path: Path,
    logger: LoggerType,
    width: int = DEFAULT_PX_WIDTH,
    height: int = DEFAULT_PX_HEIGHT,
    fps: int = 60,
    suffix: str = "avi",
    fourcc: str = "ULH0",
) -> AsyncIterator[VideoWriterInterface]:
    """Create a video writing interface as a managed context."""

    loop = asyncio.get_running_loop()

    # worked at one point, needs extra depencencies
    # str(path.with_suffix(".webm")),
    # some warning/error printed for this setting but doesn't seem to
    # matter?
    # cv2.VideoWriter_fourcc(*"VP09"),  # type: ignore

    # works out of the box
    # str(path.with_suffix(".avi")),
    # cv2.VideoWriter_fourcc(*"MJPG"),  # type: ignore

    path_str = str(path.with_suffix(f".{suffix}"))
    logger.info(
        "Attempting to open: %s width=%d height=%d codec=%s.",
        path_str,
        width,
        height,
        fourcc,
    )

    out = await loop.run_in_executor(
        None,
        cv2.VideoWriter,
        path_str,
        cv2.VideoWriter_fourcc(*fourcc),  # type: ignore
        fps,
        (width, height),
    )

    logger.info("VideoWriter backend: %s.", out.getBackendName())
    assert out.isOpened()

    try:
        yield VideoWriterInterface(out, logger, path_str)
    finally:
        await loop.run_in_executor(None, out.release)
