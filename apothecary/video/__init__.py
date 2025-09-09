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

# pylint: disable=no-member


class VideoWriterInterface(LoggerMixin):
    """A class implementing async interfaces for video writing."""

    def __init__(self, writer: cv2.VideoWriter, logger: LoggerType) -> None:
        """Initialize this instance."""

        self.writer = writer
        self.images: dict[Path, Any] = {}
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
    path: Path, logger: LoggerType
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

    out = await loop.run_in_executor(
        None,
        cv2.VideoWriter,
        str(path.with_suffix(".avi")),
        cv2.VideoWriter_fourcc(*"ULH0"),  # type: ignore
        60.0,
        (DEFAULT_PX_WIDTH, DEFAULT_PX_HEIGHT),
    )

    logger.info("VideoWriter backend: %s.", out.getBackendName())
    assert out.isOpened()

    try:
        yield VideoWriterInterface(out, logger)
    finally:
        await loop.run_in_executor(None, out.release)
