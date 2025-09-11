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
from vcorelib.paths.context import tempfile

# internal
from apothecary.audio import normalized_left_right_balance, normalized_volume
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config
from apothecary.video import DEFAULT_FPS, video_writer

DEFAULT_LOGO_WIDTH = 256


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

    write_sample_wav(Path("test.wav"), app.config_param("fps", DEFAULT_FPS))

    return 0


# pylint: disable=too-many-locals
async def prod(app: AppInfo) -> int:
    """A developmental application."""

    videos_dir = Path(
        app.config_param("videos_dir", "/mnt/c/Users/vaugh/Videos")
    )
    assert videos_dir.is_dir(), videos_dir

    source_suffix = app.config_param("source_suffix", "avi")
    suffix = app.config_param("video_suffix", "webm")
    assert suffix != source_suffix
    width = app.config_param("width", DEFAULT_LOGO_WIDTH)
    height = width

    config = SvgenConfig(project=app.config_param("project", "guild"))
    source = app.config_param("slug", "", strict=True)
    variant = app.config_param("variant", "", strict=True)

    video = videos_dir.joinpath(f"{source}.{source_suffix}")
    assert video.is_file(), video

    # Extract audio-based animation parameters.
    with tempfile(suffix=".wav") as audio:
        assert (
            await run_command(
                app.logger, "ffmpeg", "-i", str(video), "-vn", str(audio)
            )
        ).proc.returncode == 0

        fps = app.config_param("fps", DEFAULT_FPS)
        filter_depth = fps // 20

        with WaveReader.from_path(audio) as reader:
            normalized_bal = normalized_left_right_balance(
                reader, fps, filter_depth=filter_depth
            )
        with WaveReader.from_path(audio) as reader:
            normalized_vol = normalized_volume(
                reader, fps, filter_depth=filter_depth
            )

    variant_datas = [
        {
            "offset": 180 * item,
            "scale": ((normalized_vol[idx] - 0.5) / 2) + 0.5,
        }
        for idx, item in enumerate(normalized_bal)
    ]

    with TemporaryDirectory() as png_dir:
        for idx, data in enumerate(variant_datas):
            raw = await config.png(
                cosmic_logo_config,
                variant,
                data=data,
                width=width,
                height=height,
            )
            assert raw
            async with aiofiles.open(
                f"{png_dir}/{idx}.png", mode="wb"
            ) as output_fd:
                await output_fd.write(raw)

            print(f"{idx}/{len(normalized_bal)}")

        assert (
            await run_command(
                app.logger,
                "ffmpeg",
                "-framerate",
                str(fps),
                "-i",
                f"{png_dir}/%d.png",
                str(video.with_suffix(f".{suffix}")),
            )
        ).proc.returncode == 0

    return 0


async def png_wav_webm(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project=app.config_param("project", "guild"))
    variant = app.config_param("variant", "__root__")
    fps = app.config_param("fps", DEFAULT_FPS)
    suffix = app.config_param("video_suffix", "webm")
    width = DEFAULT_LOGO_WIDTH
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
    fps = app.config_param("fps", DEFAULT_FPS)
    suffix = app.config_param("video_suffix", "webm")
    fourcc = app.config_param("fourcc", "VP90")

    async with AsyncExitStack() as stack:
        audio_path = Path(app.config_param("wav", ""))
        if not audio_path.is_file():
            audio_path = stack.enter_context(tempfile(suffix=".wav"))
            write_sample_wav(audio_path, fps)

        v_path = stack.enter_context(tempfile(suffix=f".{suffix}"))
        async with video_writer(
            v_path, app.logger, fps=fps, suffix=suffix, fourcc=fourcc
        ) as writer:
            assert str(v_path) == writer.path_str

            with WaveReader.from_path(audio_path) as reader:
                normalized = normalized_left_right_balance(reader, fps)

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
