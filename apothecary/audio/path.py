"""
A module implementing path-related interfaces for audio.
"""

# built-in
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

# third-party
from vcorelib.asyncio.cli import run_command
from vcorelib.logging import LoggerType
from vcorelib.paths.context import tempfile


async def extract_audio(logger: LoggerType, video: Path, audio: Path) -> None:
    """Extract audio to a path using ffmpeg."""

    assert (
        await run_command(
            logger,
            "ffmpeg",
            "-nostdin",
            "-i",
            str(video),
            "-vn",
            str(audio),
        )
    ).proc.returncode == 0


@asynccontextmanager
async def audio_extracted(
    logger: LoggerType, video: Path, suffix: str = ".wav"
) -> AsyncIterator[Path]:
    """Get ephemeral extracted audio from a video file."""

    with tempfile(suffix=suffix) as audio:
        await extract_audio(logger, video, audio)
        yield audio
