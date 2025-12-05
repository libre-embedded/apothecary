"""
A module implementing interfaces for determining attributes of video files.
"""

# built-in
import asyncio
from logging import getLogger
from pathlib import Path

# third-party
from vcorelib.asyncio.cli import run_command
from vcorelib.logging import LoggerType

LOG = getLogger(__name__)


async def count_frames(video: Path, logger: LoggerType = LOG) -> int:
    """Count the number of frames in a video file."""

    result = await run_command(
        logger,
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-count_frames",
        "-show_entries",
        "stream=nb_read_frames",
        "-of",
        "csv=p=0",
        str(video),
        stdout=asyncio.subprocess.PIPE,
    )
    assert result.stdout, result

    return int(result.stdout.decode().rstrip())
