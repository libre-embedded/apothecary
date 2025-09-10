"""
A module implementing audio processing interfaces.
"""

# built-in
from contextlib import AsyncExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterator

# third-party
import aiofiles
from quasimoto.sampler.frequency import HasFrequencyMixin
from quasimoto.sampler.notes import Note
from quasimoto.wave.reader import WaveReader
from quasimoto.wave.writer import WaveWriter
from runtimepy.net.arbiter.info import AppInfo
from runtimepy.primitives.types.int import Int16
from vcorelib.asyncio.cli import run_command
from vcorelib.math import MovingAverage
from vcorelib.paths.context import tempfile

# internal
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config
from apothecary.video import video_writer

# new method to generate audio, stereo pan etc stuff, then generate animated
# video from it + use ffmpeg to combine audio and video to one ==
# full pipeline to source creation for final OBS product


class StereoSynth:
    """A class for synthesizing signed 16-bit stereo data."""

    def __init__(self, sample_rate: int, time: float = 0.0) -> None:
        """Initialize this instance."""

        self.time = time
        self.sample_rate = sample_rate
        self.sample_period = 1.0 / self.sample_rate
        self.tones = [
            HasFrequencyMixin(frequency=Note.C.frequency()),
            HasFrequencyMixin(frequency=Note.EB.frequency()),
            HasFrequencyMixin(frequency=Note.G.frequency()),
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
) -> None:
    """Write sample WAV audio data."""

    with WaveWriter.from_path(path) as writer:
        assert writer.channels == 2

        primitive_type = Int16
        assert primitive_type.int_bounds
        bounds = primitive_type.int_bounds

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


async def synth(app: AppInfo) -> int:
    """A developmental application."""

    write_sample_wav(Path("test.wav"), app.config_param("fps", 60))

    return 0


def stereo_chunks(
    reader: WaveReader, fps: int
) -> Iterator[tuple[list[int], list[int]]]:
    """Iterate over stereo chunks."""

    # assume stereo
    assert reader.channels == 2, reader.channels

    for chunk in reader.chunked_samples(reader.sample_rate // fps):
        left = []
        right = []
        for left_s, right_s in chunk:
            left.append(left_s)
            right.append(right_s)
        yield left, right


def normalized_volume(
    reader: WaveReader, fps: int, filter_depth: int = 0
) -> list[float]:
    """Get normalized overall-volume values per frame."""

    values = []
    min_val = None
    max_val = None

    for left, right in stereo_chunks(reader, fps):
        val = (sum(abs(x) for x in left) + sum(abs(x) for x in right)) / 2.0

        if min_val is None:
            min_val = val
        else:
            min_val = min(min_val, val)

        if max_val is None:
            max_val = val
        else:
            max_val = max(max_val, val)

        values.append(val)

    assert min_val is not None
    assert max_val is not None
    val_range = max_val - min_val

    normalized = [(x - min_val) / val_range for x in values]

    if filter_depth > 1:
        avg = MovingAverage(depth=filter_depth)
        normalized = [avg(x) for x in normalized]

    return normalized


def normalized_left_right_balance(  # pylint: disable=too-many-locals
    reader: WaveReader, fps: int, filter_depth: int = 0
) -> list[float]:
    """
    Get an animation parameter (domain -0.5 to 0.5) based on L/R balance of
    audio. Creates one parameter per video frame. Can also apply an averaging
    filter.
    """

    animation_param = []
    min_val = 0.0
    max_val = 0.0

    for left, right in stereo_chunks(reader, fps):
        left_sum = sum(abs(x) for x in left)
        right_sum = sum(abs(x) for x in right)

        if left_sum == 0 and right_sum == 0:
            result = 0.0
        else:
            result = (right_sum / (left_sum + right_sum)) - 0.5
            min_val = min(min_val, result)
            max_val = max(max_val, result)

        animation_param.append(result)

    offset = -((min_val + max_val) / 2)
    scalar = 1.0 / (max_val - min_val)

    normalized = [scalar * (x + offset) for x in animation_param]

    if filter_depth > 1:
        avg = MovingAverage(depth=filter_depth)
        normalized = [avg(x) for x in normalized]

    return normalized


async def png_wav_webm(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project=app.config_param("project", "guild"))
    variant = app.config_param("variant", "__root__")
    fps = app.config_param("fps", 60)
    suffix = app.config_param("video_suffix", "webm")
    width = 256
    height = width
    filter_depth = fps // 12

    async with AsyncExitStack() as stack:
        audio_path = stack.enter_context(tempfile(suffix=".wav"))
        write_sample_wav(audio_path, fps)

        with WaveReader.from_path(audio_path) as reader:
            normalized_bal = normalized_left_right_balance(
                reader, fps, filter_depth=filter_depth
            )

        with WaveReader.from_path(audio_path) as reader:
            normalized_vol = normalized_volume(
                reader, fps, filter_depth=filter_depth
            )

        assert len(normalized_bal) == len(normalized_vol)

        with TemporaryDirectory() as png_dir:
            for idx, item in enumerate(normalized_bal):
                raw = await config.png(
                    cosmic_logo_config,
                    variant,
                    data={
                        "offset": 180 * item,
                        "scale": ((normalized_vol[idx] - 0.5) / 2) + 0.5,
                    },
                    width=width,
                    height=height,
                )
                assert raw
                async with aiofiles.open(
                    f"{png_dir}/{idx}.png", mode="wb"
                ) as output_fd:
                    await output_fd.write(raw)

                print(f"{idx}/{len(normalized_bal)}")

            video_path = stack.enter_context(tempfile(suffix=f".{suffix}"))
            await run_command(
                app.logger,
                "ffmpeg",
                "-framerate",
                str(fps),
                "-i",
                f"{png_dir}/%d.png",
                str(video_path),
            )

            await run_command(
                app.logger,
                "ffmpeg",
                "-y",
                "-i",
                str(audio_path),
                "-i",
                str(video_path),
                "-c:v",
                "copy",
                f"test.{suffix}",
            )

    return 0


async def dev(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project=app.config_param("project", "guild"))
    variant = app.config_param("variant", "__root__")
    fps = app.config_param("fps", 60)
    suffix = app.config_param("video_suffix", "webm")
    fourcc = app.config_param("fourcc", "VP90")

    async with AsyncExitStack() as stack:
        audio_path = stack.enter_context(tempfile(suffix=".wav"))
        write_sample_wav(audio_path, fps)

        v_path = stack.enter_context(tempfile(suffix=f".{suffix}"))
        async with video_writer(
            v_path, app.logger, fps=fps, suffix=suffix, fourcc=fourcc
        ) as writer:
            assert str(v_path) == writer.path_str

            with WaveReader.from_path(audio_path) as reader:
                normalized = normalized_left_right_balance(reader, fps)

            # now animate scale based on overall volume

            # iterate in nprocs chunks, schedule all then wait for them all
            for idx, item in enumerate(normalized):
                raw = await config.png(
                    cosmic_logo_config, variant, data={"offset": 180 * item}
                )
                assert raw is not None
                await writer.write(raw)
                print(f"frame {idx}/{len(normalized)}")

        await run_command(
            app.logger,
            "ffmpeg",
            "-y",
            "-i",
            str(audio_path),
            "-i",
            str(v_path),
            "-c:v",
            "copy",
            f"test.{suffix}",
        )

    return 0
