"""
A module implementing interfaces for generating sample audio.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack, ExitStack
from enum import Enum, auto
from logging import getLogger
from os import cpu_count
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterable, Iterator, Optional

# third-party
import aiofiles
import numpy as np
from quasimoto.sampler.frequency import HasFrequencyMixin
from quasimoto.sampler.notes import Note
from quasimoto.wave.reader import WaveReader
from quasimoto.wave.writer import WaveWriter
from runtimepy.primitives.types.int import Int16
from scipy.fft import rfft
from vcorelib.asyncio.cli import run_command
from vcorelib.logging import LoggerType, log_time
from vcorelib.math import nano_str, to_nanos
from vcorelib.math.analysis.rate import RateTracker
from vcorelib.paths.context import tempfile

from apothecary.audio import (
    StereoChunk,
    linear_normalize,
    normalized_left_right_balance_chunks,
    normalized_volume_chunks,
    stereo_chunks,
)

# internal
from apothecary.math import symmetric_average
from apothecary.svgen.animations import (
    AnimationData,
    FrameDataGenerator,
    FrameDataGeneratorMeta,
    default_frame_data_meta,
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

    def advance_sample(self) -> None:
        """Advance one sample forward in time."""
        self.time += self.sample_period

    def video_frames(self, fps: int, count: int = 1) -> Iterator[float]:
        """Get sample times for a full video frame's worth of samples."""

        for _ in range(count):
            for __ in range(self.sample_rate // fps):
                yield self.time
                self.advance_sample()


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
        timer = StereoSynth(writer.sample_rate)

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


class FrameDataStrategy(Enum):
    """An enumeration for frame data strategies."""

    # for animations that will leverage a balance and volume param per frame
    BALANCE_VOLUME = auto()
    # for animations that select either left or right data to animate with as
    # mono, or otherwise use raw left and right sample data
    LEFT_RIGHT = auto()
    # for raw sample data, i.e. waveform animations
    RAW = auto()
    # for raw sample fourier transform data, i.e. waveform animations
    FFT = auto()


BATCH_SIZE = 48000 // 60


def fft_48khz_60fps(
    param: list[int], batch_size: int = BATCH_SIZE
) -> list[float]:
    """Frequency domain conversion for canonical audio channel."""

    iterations = []
    num_samples = len(param)
    num_batches = num_samples // batch_size
    hanning = np.hanning(batch_size)
    for iter_idx in range(num_batches):

        storage = np.zeros(batch_size, dtype=int)
        start_idx = iter_idx * batch_size
        for idx in range(min(num_samples, batch_size)):
            if start_idx + idx < num_samples:
                storage[idx] = param[start_idx + idx]

        iterations.append(
            np.abs(
                rfft(  # pylint: disable=no-member
                    # assumes 16-bit signed
                    (storage.astype(np.float64) / 32768) * hanning,
                    overwrite_x=True,
                ).real
            )
            / num_batches
        )

    if not iterations:
        result = np.zeros((batch_size // 2) + 1, dtype=int)
    elif len(iterations) == 1:
        result = iterations[0]
    else:
        result = np.sum(iterations, axis=0)

    length = len(result)
    for idx in range(length):
        result[idx] *= idx / length

    return result  # type: ignore


def normalized_fft_data(
    channel: list[list[int]], filter_depth: int
) -> list[list[float]]:
    """Get FFT frame data for one channel."""

    result = [fft_48khz_60fps(x) for x in channel]
    num_frames = len(result)

    # Ensure uniform bins.
    num_bins = len(result[0])
    for idx in range(num_frames):
        assert len(result[idx]) == num_bins, (idx, len(result[idx]), num_bins)

    # Organize by bin for averaging.
    by_bin = {
        idx: symmetric_average(filter_depth, [x[idx] for x in result])
        for idx in range(num_bins)
    }

    # Convert back.
    result = [
        [by_bin[bin_idx][idx] for bin_idx in range(num_bins)]
        for idx in range(num_frames)
    ]

    # Normalize to 1.0 max.
    max_val = 0.0
    for frame in result:
        for point in frame:
            max_val = max(max_val, point)
    result = [[x / max_val for x in frame] for frame in result]

    return result


def fft_left_right(
    left: list[list[int]], right: list[list[int]], filter_depth: int
) -> tuple[list[list[float]], list[list[float]]]:
    """Get FFT frame data from audio frame data."""

    return normalized_fft_data(left, filter_depth), normalized_fft_data(
        right, filter_depth
    )


def normalized_left_right(
    data: Iterable[StereoChunk], filter_depth: int = 0, normalize: bool = True
) -> tuple[list[float], list[float]]:
    """
    Maps normalized left-channel values to param1 and right-channel values to
    param2.
    """

    param1: list[float] = []
    param2: list[float] = []
    for left, right in data:
        param1.append(sum(abs(x) for x in left))
        param2.append(sum(abs(x) for x in right))

    if filter_depth > 1:
        # avg = MovingAverage(depth=filter_depth)
        # param1 = [avg(x) for x in param1]
        # avg.reset()
        # param2 = [avg(x) for x in param2]
        param1 = symmetric_average(filter_depth, param1)
        param2 = symmetric_average(filter_depth, param2)

    if normalize:
        param1 = linear_normalize(param1)
        param2 = linear_normalize(param2)

    return param1, param2


async def gen_frame_data(
    fps: int,
    frame_data: FrameDataGenerator,
    filter_depth: int = 0,
    logger: LoggerType = LOG,
    audio: Path = None,
    raw: AnimationData = None,
    strategy: FrameDataStrategy = FrameDataStrategy.BALANCE_VOLUME,
) -> list[dict[str, Any]]:
    """Get frame animation parameters from audio."""

    if raw is not None:
        param1, param2 = raw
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
                if strategy == FrameDataStrategy.BALANCE_VOLUME:
                    param1 = normalized_left_right_balance_chunks(
                        data, filter_depth=filter_depth
                    )
                    param2 = normalized_volume_chunks(
                        data, filter_depth=filter_depth
                    )
                elif strategy == FrameDataStrategy.LEFT_RIGHT:
                    param1, param2 = normalized_left_right(
                        data, filter_depth=filter_depth
                    )
                else:
                    param1 = []
                    param2 = []
                    for left, right in data:
                        param1.append(left)  # type: ignore
                        param2.append(right)  # type: ignore

                    if strategy == FrameDataStrategy.FFT:
                        param1, param2 = fft_left_right(  # type: ignore
                            param1,  # type: ignore
                            param2,  # type: ignore
                            filter_depth,
                        )

    assert len(param1) == len(param2), (strategy, len(param1), len(param2))

    return [frame_data(inst1, inst2) for inst1, inst2 in zip(param1, param2)]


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
    raw: AnimationData = None,
    strategy: FrameDataStrategy = FrameDataStrategy.BALANCE_VOLUME,
    dry_run: bool = False,
) -> int:
    """Generate a logo graphic animation."""

    logger.info("%dx%dpx %dfps (%s) %s", width, height, fps, variant, output)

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
            strategy=strategy,
        )
        num_frames = len(frames)

        if dry_run:
            logger.info("Dry-run only (%d frames).", num_frames)
            return num_frames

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
                "-nostdin",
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
                "-nostdin",
                "-y",
                "-i",
                str(audio),
                "-i",
                str(first_pass),
                "-c:v",
                "copy",
                # not possible for webm, better to keep .wav audio separate
                # "-c:a",
                # "flac",
                str(output),
            )

    return num_frames
