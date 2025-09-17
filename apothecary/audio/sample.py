"""
A module implementing interfaces for generating sample audio.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack, ExitStack
from logging import getLogger
from os import cpu_count
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable, Iterator, Optional

# third-party
import aiofiles
from quasimoto.sampler.frequency import HasFrequencyMixin
from quasimoto.sampler.notes import Note
from quasimoto.wave.reader import WaveReader
from quasimoto.wave.writer import WaveWriter
from runtimepy.primitives.types.int import Int16
from vcorelib.asyncio.cli import run_command
from vcorelib.logging import LoggerType, log_time
from vcorelib.math import nano_str, to_nanos
from vcorelib.math.analysis.rate import RateTracker
from vcorelib.paths.context import tempfile

# internal
from apothecary.audio import (
    normalized_left_right_balance_chunks,
    normalized_volume_chunks,
    stereo_chunks,
)
from apothecary.svgen.config import SvgComposer, SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config

LOG = getLogger(__name__)


class StereoSynth:
    """A class for synthesizing signed 16-bit stereo data."""

    def __init__(self, sample_rate: int, time: float = 0.0) -> None:
        """Initialize this instance."""

        self.time = time
        self.sample_rate = sample_rate
        self.sample_period = 1.0 / self.sample_rate
        self.tones = [
            HasFrequencyMixin(frequency=Note.A.frequency(-1)),
            HasFrequencyMixin(frequency=Note.C.frequency(-1)),
            HasFrequencyMixin(frequency=Note.E.frequency(-2)),
            HasFrequencyMixin(frequency=Note.A.frequency()),
            HasFrequencyMixin(frequency=Note.C.frequency()),
            HasFrequencyMixin(frequency=Note.E.frequency(-1)),
        ]

    def video_frames(self, fps: int, count: int = 1) -> Iterator[float]:
        """Get sample times for a full video frame's worth of samples."""

        for _ in range(count):
            for __ in range(self.sample_rate // fps):
                yield self.time
                self.time += self.sample_period


def write_sample_wav(  # pylint: disable=too-many-branches
    path: Path,
    fps: int,
    primitive_type=Int16,
) -> None:
    """Write sample WAV audio data."""

    assert primitive_type.int_bounds
    bounds = primitive_type.int_bounds

    with WaveWriter.from_path(path) as writer:
        assert writer.channels == 2

        samples: list[tuple[int, int]] = []
        left_gain = 0.0
        right_gain = 0.0

        def write_frame() -> None:
            """Write a frame of video based on current gain values."""

            for time in timer.video_frames(fps):
                raw = sum(tone.sin(time) for tone in timer.tones) / len(
                    timer.tones
                )
                samples.append(
                    (
                        int(bounds.max * left_gain * raw),
                        int(bounds.max * right_gain * raw),
                    )
                )

        steps = fps
        step = 1.0 / steps

        timer = StereoSynth(writer.sample_rate)

        for _ in range(steps):
            left_gain += step
            write_frame()

        for _ in range(steps):
            left_gain -= step
            write_frame()

        for _ in range(steps):
            right_gain += step
            write_frame()

        for _ in range(steps):
            right_gain -= step
            write_frame()

        for _ in range(steps):
            left_gain += step
            right_gain += step
            write_frame()

        for _ in range(steps):
            left_gain -= step
            right_gain -= step
            write_frame()

        for _ in range(2):
            for _ in range(steps // 2):
                left_gain += step
                right_gain += step
                write_frame()

            for _ in range(steps // 2):
                left_gain -= step
                right_gain += step
                write_frame()

            for _ in range(steps // 2):
                left_gain += step
                right_gain -= step
                write_frame()

            for _ in range(steps // 2):
                left_gain += step
                right_gain -= step
                write_frame()

            for _ in range(steps // 2):
                left_gain -= step
                right_gain += step
                write_frame()

            for _ in range(steps // 2):
                left_gain -= step
                right_gain -= step
                write_frame()

        writer.write(samples)


FrameDataGenerator = Callable[[float, float], dict[str, Any]]
FrameDataGeneratorMeta = Callable[[int, int, int], FrameDataGenerator]


def default_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        volume_scalar = ((volume - 0.5) / 2) + 0.5

        dx = ((balance - 0.5) / 4) + (1 / 8)
        dy = -((volume - 0.5) / 4)

        return {
            "offset": 180 * balance,
            "scale": volume_scalar,
            "opacity": volume_scalar,
            "gradient_magnitude": volume / 2,
            "translation": {
                # this assumes canvas width and aspect ratio
                "dx": dx * 100.0,
                "dy": dy * 100.0,
            },
            # nothing can render these yet
            # "circle": {"shadow": {"stdDeviation": volume * 3}},
        }

    return frame_data


async def gen_frame_data(
    fps: int,
    frame_data: FrameDataGenerator,
    filter_depth: int = 0,
    logger: LoggerType = LOG,
    audio: Path = None,
    raw: tuple[list[float], list[float]] = None,
) -> list[dict[str, Any]]:
    """Get frame animation parameters from audio."""

    if raw is not None:
        normalized_bal, normalized_vol = raw
    else:
        assert audio is not None

        with log_time(
            logger,
            "(%s) Deriving per-frame animation parameters",
            audio.name,
            reminder=True,
        ):
            with WaveReader.from_path(audio) as reader:
                data = list(stereo_chunks(reader, fps))
                normalized_bal = normalized_left_right_balance_chunks(
                    data, filter_depth=filter_depth
                )
                normalized_vol = normalized_volume_chunks(
                    data, filter_depth=filter_depth
                )

    assert len(normalized_bal) == len(normalized_vol)

    return [
        frame_data(balance, volume)
        for balance, volume in zip(normalized_bal, normalized_vol)
    ]


async def logo_graphic(  # pylint: disable=too-many-locals
    output: Path,
    config: SvgenConfig,
    variant: str,
    fps: int,
    width: int,
    height: int,
    compose: SvgComposer = cosmic_logo_config,
    frame_data: FrameDataGeneratorMeta = default_frame_data_meta,
    filter_depth: int = 0,
    audio: Path = None,
    logger: LoggerType = LOG,
    add_audio: bool = False,
    img_dir: Path = None,
    raw: tuple[list[float], list[float]] = None,
) -> None:
    """Generate a logo graphic animation."""

    with ExitStack() as stack:
        # Generate a sample audio file if no other audio data source was
        # provided.
        if raw is None and (audio is None or not audio.is_file()):
            with log_time(
                logger,
                "Generating sample audio (audio=%s)",
                audio,
                reminder=True,
            ):
                audio = stack.enter_context(tempfile(suffix=".wav"))
                write_sample_wav(audio, fps)

        # Get frame data.
        generator = frame_data(width, height, fps)
        frames = await gen_frame_data(
            fps,
            generator,
            filter_depth=filter_depth,
            logger=logger,
            audio=audio,
            raw=raw,
        )
        num_frames = len(frames)

        tasks: list[asyncio.Task[Optional[bytes]]] = []
        gen_idx: int = 0
        write_idx: int = 0
        nproc: int = cpu_count() or 1
        rate = RateTracker(depth=nproc)

        if img_dir is None:
            img_dir = Path(stack.enter_context(TemporaryDirectory()))

        while write_idx < num_frames:
            while len(tasks) < nproc and gen_idx < num_frames:
                tasks.append(
                    asyncio.create_task(
                        config.png(
                            compose,
                            variant,
                            data=frames[gen_idx],
                            width=width,
                            height=height,
                        )
                    )
                )
                gen_idx += 1

            assert tasks

            async with AsyncExitStack() as astack:
                write_tasks = []

                for result in await asyncio.gather(*tasks):
                    assert result
                    output_fd = await astack.enter_async_context(
                        aiofiles.open(f"{img_dir}/{write_idx}.png", mode="wb")
                    )
                    write_idx += 1
                    write_tasks.append(
                        asyncio.create_task(output_fd.write(result))
                    )

                await asyncio.gather(*write_tasks)
                count = rate(value=len(write_tasks))
                logger.info(
                    "(%s) %d/%d %.2f/s - %ss (%.2f%%)",
                    output.name,
                    write_idx,
                    num_frames,
                    count,
                    nano_str(
                        to_nanos(
                            (num_frames - write_idx) / count if count else 60.0
                        ),
                        is_time=True,
                    ),
                    100.0 * (write_idx / num_frames),
                )

            tasks = []

        first_pass = output
        if add_audio:
            first_pass = stack.enter_context(tempfile(suffix=output.suffix))

        assert (
            await run_command(
                logger,
                "ffmpeg",
                "-y",
                "-framerate",
                str(fps),
                "-i",
                f"{img_dir}/%d.png",
                "-lossless",
                "1",
                "-an",
                str(first_pass),
            )
        ).proc.returncode == 0

        if add_audio:
            await run_command(
                logger,
                "ffmpeg",
                "-y",
                "-i",
                str(audio),
                "-i",
                str(first_pass),
                "-c:v",
                "copy",
                str(output),
            )
