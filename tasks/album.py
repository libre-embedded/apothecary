"""
A module implementing album-related tasks.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack
import math
from pathlib import Path
from typing import Any, Iterator, cast

# third-party
import numpy as np
from quasimoto.sampler.frequency import HasFrequencyMixin
from quasimoto.sampler.notes import Note
from quasimoto.wave.writer import WaveWriter
from runtimepy.net.arbiter.info import AppInfo
from runtimepy.primitives.types.int import Int16
from scipy.fft import rfft, rfftfreq
from svgen.attribute.viewbox import ViewBox
from svgen.cartesian.mutate import Translation
from svgen.cartesian.point import Point
from svgen.element import Element
from svgen.element.path import PathBuilder, PathCmd
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command
from vcorelib.paths.context import tempfile

# internal
from apothecary.audio.sample import (
    FrameDataStrategy,
    StereoSynth,
    logo_graphic,
)
from apothecary.obs import ObsWebsocketConnection
from apothecary.obs.animations import AnimationManager
from apothecary.obs.context import (
    app_common_path,
    app_videos_path,
    app_windows_common,
    obs_film,
)
from apothecary.obs.film import RESTART, ObsFilm
from apothecary.obs.settings import VideoType
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.animations.logo import (
    background_frame_data_meta,
    corner_frame_data_meta,
)
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.background import animated_background_config
from apothecary.video.measure import count_frames


class WaveformWriter:
    """A class implementing an interface for writing stereo waveforms."""

    def __init__(self, writer: WaveWriter, fps: int) -> None:
        """Initialize this instance."""

        assert writer.channels == 2
        self.writer = writer
        self.samples: list[tuple[int, int]] = []
        self.left_tone = HasFrequencyMixin(frequency=Note.A.frequency(-1))
        self.left_gain = 0.0
        self.right_tone = HasFrequencyMixin(frequency=Note.A.frequency(-1))
        self.right_gain = 0.0
        self.timer = StereoSynth(self.writer.sample_rate)
        assert Int16.int_bounds
        self.bounds = Int16.int_bounds
        self.fps = fps

    def write_sample(self) -> None:
        """Write a frame of video based on current gain values."""

        self.samples.append(
            (
                int(
                    self.bounds.max
                    * self.left_gain
                    * self.left_tone.by_shape[
                        cast(int, self.left_tone.shape.value)
                    ](self.timer.time)
                ),
                int(
                    self.bounds.max
                    * self.right_gain
                    * self.right_tone.by_shape[
                        cast(int, self.right_tone.shape.value)
                    ](self.timer.time)
                ),
            )
        )
        self.timer.advance_sample()

    def write_frame(self, count: int = 1) -> None:
        """Write a single video frame of samples."""

        for _ in range(count):
            for __ in range(self.writer.sample_rate // self.fps):
                self.write_sample()


async def sample_audio(app: AppInfo) -> int:
    """Generate sample audio for animation testing."""

    with WaveWriter.from_path(
        app_videos_path(app).joinpath("sweep.wav")
    ) as writer:
        wave = WaveformWriter(writer, app.config_param("fps", 0, strict=True))

        for left_gain, right_gain in [
            (1.0, 1.0),
            (1.0, 0.0),
            (0.0, 1.0),
            (0.5, 0.5),
        ]:
            wave.left_gain = left_gain
            wave.right_gain = right_gain

            for harmonic in [1, -1, -1, 1]:
                for _ in range(4):
                    wave.write_frame(count=30)
                    wave.left_tone.next_shape()
                    wave.right_tone.next_shape()

                wave.left_tone.frequency.value = wave.left_tone.harmonic(
                    harmonic
                )
                wave.right_tone.frequency.value = wave.right_tone.harmonic(
                    harmonic
                )

        writer.write(wave.samples)

    return 0


async def concatenate_audio(app: AppInfo) -> Path:
    """A developmental application."""

    base = app_videos_path(app)
    suffix = app.config_param("audio_suffix", "", strict=True)

    concatenated = base.joinpath(f"concatenated.{suffix}")
    if not concatenated.is_file():
        with tempfile(suffix=".txt") as list_file:
            with list_file.open("w", encoding=DEFAULT_ENCODING) as path_fd:
                for path in base.joinpath("le16_48k").iterdir():
                    path_fd.write(f"file '{path}'\n")

            assert (
                await run_command(
                    app.logger,
                    "ffmpeg",
                    "-nostdin",
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(list_file),
                    "-acodec",
                    "copy",
                    str(concatenated),
                )
            ).proc.returncode == 0

    return concatenated


def normalize_int16(value: int, height: int, stroke_width: int) -> float:
    """Get a normalized y coordinate for a 16-bit sample value."""

    half_height = (height - stroke_width) // 2
    norm_value = (value / 2**15) * half_height
    return norm_value + half_height + (stroke_width // 2)


def fft_waveform_config_raw(
    viewbox: ViewBox, config: dict[str, Any], channel: str
) -> Iterator[Element]:
    """Create a path for the waveform."""

    del viewbox

    points = config[channel]

    builder = PathBuilder()

    scalar = config["height"]

    def x_coord(idx: int) -> float:
        """Get x coordinate."""
        return cast(int, config["width"]) * (
            math.log2(idx) / math.log2(len(points))
        )

    builder.point(Point(), PathCmd.MOVE)

    curr_y = scalar * points[0]

    assert curr_y == 0  # dc bias ignored
    # builder.point(Point(y=curr_y), PathCmd.LINE)

    prev_y = curr_y
    prev_x = 0.0
    for idx, point in enumerate(points[1:]):
        curr_y = scalar * point
        curr_x = x_coord(idx + 1)
        builder.translation(
            Translation(dx=curr_x - prev_x, dy=curr_y - prev_y), PathCmd.LINE
        )
        prev_y = curr_y
        prev_x = curr_x

    builder.point(Point(), PathCmd.LINE)
    builder.close()
    yield builder.path(
        fill="white",  # get from config
        opacity=0.25,  # get from config
    )


def waveform_config_raw(
    viewbox: ViewBox, config: dict[str, Any], channel: str
) -> Iterator[Element]:
    """Create a path for the waveform."""

    # Ensure canvas size agrees with config variant.
    assert config["width"] == config["canvas_width"]
    assert config["height"] == config["canvas_height"]
    height = config["height"]

    del viewbox

    points = config[channel]

    builder = PathBuilder()

    stroke_width = 2  # get from config

    # Initial position.
    curr_y = normalize_int16(points[0], height, stroke_width)
    builder.point(Point(y=curr_y), PathCmd.MOVE)
    prev_y = curr_y
    for point in points[1:]:
        curr_y = normalize_int16(point, height, stroke_width)
        builder.translation(
            Translation(dx=1, dy=curr_y - prev_y), PathCmd.LINE
        )
        prev_y = curr_y

    yield builder.path(
        stroke="white",  # get from config
        fill="none",
        attrib={
            "stroke-width": stroke_width,
            "stroke-opacity": 0.75,  # get from config
        },
    )


def waveform_config_left(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create a path for the waveform."""

    yield from waveform_config_raw(viewbox, config, "left")


def fft_waveform_config_left(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create a path for the waveform."""

    yield from fft_waveform_config_raw(viewbox, config, "left")


def waveform_config_right(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create a path for the waveform."""

    yield from waveform_config_raw(viewbox, config, "right")


def fft_waveform_config_right(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create a path for the waveform."""

    yield from fft_waveform_config_raw(viewbox, config, "right")


def raw_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del fps

    def frame_data(left: list[int], right: list[int]) -> dict[str, Any]:
        """Raw frame data."""
        return {
            "left": left,
            "right": right,
            "canvas_width": width,
            "canvas_height": height,
        }

    return frame_data  # type: ignore


async def query_transform(app: AppInfo) -> int:
    """Query source transform."""

    item_id = 2  # 43
    scene = "Scene"  # "Wow"

    async with AsyncExitStack() as stack:
        film = ObsFilm(stack, app.single(kind=ObsWebsocketConnection))
        print(await film.get_transform(item_id, scene=scene))

        await asyncio.sleep(2)

    # await app.stop.wait()

    return 0


async def album_base(  # pylint: disable=too-many-locals,too-many-statements
    app: AppInfo,
    kind: VideoType,
) -> int:
    """Create animations for irradiated music video."""

    assert await waveform_webms(app) == 0

    async with obs_film(app, kind=kind) as (film, prefix):
        canvas_width, canvas_height = kind.width_height(app)
        is_portrait = canvas_height > canvas_width

        scene = f"Album {'Short' if is_portrait else 'Video'}"
        await film.add_scene(scene, switch=True)

        fps = app.config_param("fps", 0, strict=True)
        animations = AnimationManager(
            fps,
            film,
            prefix,
            app_common_path(app),
            app_windows_common(app),
            scene,
        )

        sources = []

        # Add music.
        path = app_videos_path(app)
        audio = path.joinpath("concatenated.wav")
        source = "audio"
        if audio.is_file():
            await film.create_input(
                source,
                "ffmpeg_source",
                scene=scene,
                local_file=prefix + audio.name,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[1],
                lock=True,
            )
            sources.append(source)

        suffix = app.config_param("animation_suffix", "", strict=True)

        # Add background.
        source = "background"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=prefix + "background"
            f"{'-vertical' if is_portrait else ''}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            lock=True,
            mute=True,
        )
        sources.append(source)

        # Add ffts.
        source = "left_fft"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=prefix + f"{source}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        transform_kwargs: dict[str, Any] = {
            "scene": scene,
            "rotation": 270,
            "positionY": canvas_height,
            "lock": True,
        }
        if is_portrait:
            await film.set_transform(
                item_id,
                scaleX=canvas_height / canvas_width,
                **transform_kwargs,
            )
        else:
            await film.set_transform(
                item_id,
                scaleY=(canvas_width // 2) / (canvas_height // 2),
                **transform_kwargs,
            )
        sources.append(source)
        source = "right_fft"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=prefix + f"{source}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        transform_kwargs["rotation"] = 90
        transform_kwargs["positionX"] = canvas_width
        if is_portrait:
            await film.set_transform(
                item_id,
                scaleX=-(canvas_height / canvas_width),
                **transform_kwargs,
            )
        else:
            await film.set_transform(
                item_id,
                scaleX=-1,
                scaleY=(canvas_width // 2) / (canvas_height // 2),
                **transform_kwargs,
            )
        sources.append(source)

        # Add logo.
        source = "logo"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=prefix + f"logo.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        logo_width = round(min(canvas_width, canvas_height) * 0.9)
        await film.set_transform(
            item_id,
            scene=scene,
            positionY=(canvas_height - logo_width) // 2,
            positionX=(canvas_width - logo_width) // 2,
            lock=True,
        )
        sources.append(source)

        # Add left and right channels.
        waveform_height = 474  # svgen config source of truth
        waveform_width = 800
        source = "left"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=prefix + f"{source}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        x_offset = waveform_height
        if not is_portrait:
            x_offset += round(min(canvas_width, canvas_height) * 0.1)
        else:
            x_offset += (canvas_width - (2 * waveform_height)) // 4
        await film.set_transform(
            item_id,
            scene=scene,
            rotation=90,
            width=canvas_height,
            scaleX=canvas_height / waveform_width,
            positionX=x_offset,
            lock=True,
        )
        sources.append(source)
        source = "right"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=prefix + f"{source}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        await film.set_transform(
            item_id,
            scene=scene,
            width=canvas_height,
            rotation=90,
            scaleX=canvas_height / waveform_width,
            scaleY=-1.0,
            positionX=canvas_width - x_offset,
            lock=True,
        )
        sources.append(source)

        await film.pause_and_cursor(fps, *sources)

        intro_outro_name = f"{'9x16' if is_portrait else '16x9'}-wh-2.{suffix}"
        intro = animations.stage_source("intro", intro_outro_name)
        outro = animations.stage_source("outro", intro_outro_name)
        await animations.add_staged_sources()

        # Play animations and audio.
        animations.builder.source_action(*sources)

        with animations.builder.recording():
            # Play intro.
            animations.builder.source_action(intro, action=RESTART)

            # Handle sleeping full duration and playing intro.
            outro_count = animations.counts["outro"][intro_outro_name]
            animations.builder.sleep(
                await count_frames(
                    app_videos_path(app).joinpath(f"logo.{suffix}")
                )
                - outro_count
            )
            animations.builder.source_action(outro, action=RESTART)
            animations.builder.sleep(outro_count)

        await animations.film.conn.batch(*animations.builder.build())
        film.conn.log_stats()

    return 0


async def horizontal(app: AppInfo) -> int:
    """Create animations for irradiated music video."""
    return await album_base(app, VideoType.STANDARD)


async def vertical(app: AppInfo) -> int:
    """Create animations for irradiated music video."""
    return await album_base(app, VideoType.FULL_SHORT)


async def fft_waveform_webms(app: AppInfo) -> int:
    """A developmental application."""

    sample_rate = app.config_param("audio_sample_rate", 0, strict=True)
    fps = app.config_param("fps", 0, strict=True)
    assert sample_rate % fps == 0, (sample_rate, fps)

    batch_size = (sample_rate // fps) // 4

    hanning = np.hanning(batch_size)
    print(hanning)

    frequencies = rfftfreq(batch_size, 4 / sample_rate)
    print(frequencies)

    # [
    #     rfft(  # pylint: disable=no-member
    #         (x.astype(np.float64) / self.normal_divisor)
    #         * self.hanning,
    #         overwrite_x=True,
    #     ).real
    #     for x in self.channels
    # ],
    print(rfft)

    return 0


async def waveform_webms_audio(
    app: AppInfo, audio: Path, logo: bool = False, background: bool = False
) -> int:
    """A developmental application."""

    base = app_videos_path(app)

    canvas_width, canvas_height = VideoType.STANDARD.width_height(app)
    logo_width = round(min(canvas_width, canvas_height) * 0.9)

    # build per-frame l/r and fft waveform webms
    fps = app.config_param("fps", 0, strict=True)
    sample_rate = app.config_param("audio_sample_rate", 0, strict=True)
    assert sample_rate % fps == 0

    config = SvgenConfig(project="guild")
    variant = "waveform"

    tasks = []

    suffix = app.config_param("animation_suffix", "", strict=True)
    output = base.joinpath(f"left.{suffix}")
    if not output.is_file():
        tasks.append(
            asyncio.create_task(
                logo_graphic(
                    output,
                    config,
                    variant,
                    fps,
                    sample_rate // fps,  # one point per column
                    (canvas_width - logo_width)
                    // 2,  # use empty space left from logo
                    compose=waveform_config_left,
                    frame_data=raw_frame_data_meta,
                    strategy=FrameDataStrategy.RAW,
                    audio=audio,
                )
            )
        )

    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)
    output = base.joinpath(f"left_fft.{suffix}")
    if not output.is_file():
        tasks.append(
            asyncio.create_task(
                logo_graphic(
                    output,
                    config,
                    variant,
                    fps,
                    min(canvas_width, canvas_height),
                    min(canvas_width, canvas_height) // 2,
                    compose=fft_waveform_config_left,
                    frame_data=raw_frame_data_meta,
                    strategy=FrameDataStrategy.FFT,
                    audio=audio,
                    filter_depth=filter_depth * 3,
                )
            )
        )

    output = base.joinpath(f"right.{suffix}")
    if not output.is_file():
        tasks.append(
            asyncio.create_task(
                logo_graphic(
                    output,
                    config,
                    variant,
                    fps,
                    sample_rate // fps,  # one point per column
                    (canvas_width - logo_width)
                    // 2,  # use empty space left from logo
                    compose=waveform_config_right,
                    frame_data=raw_frame_data_meta,
                    strategy=FrameDataStrategy.RAW,
                    audio=audio,
                )
            )
        )

    output = base.joinpath(f"right_fft.{suffix}")
    if not output.is_file():
        tasks.append(
            asyncio.create_task(
                logo_graphic(
                    output,
                    config,
                    variant,
                    fps,
                    min(canvas_width, canvas_height),
                    min(canvas_width, canvas_height) // 2,
                    compose=fft_waveform_config_right,
                    frame_data=raw_frame_data_meta,
                    strategy=FrameDataStrategy.FFT,
                    audio=audio,
                    filter_depth=filter_depth * 3,
                )
            )
        )

    if logo:
        output = base.joinpath(f"logo.{suffix}")
        if not output.is_file():
            tasks.append(
                asyncio.create_task(
                    logo_graphic(
                        output,
                        config,
                        "white",
                        fps,
                        logo_width,
                        logo_width,
                        frame_data=corner_frame_data_meta,
                        audio=audio,
                        filter_depth=filter_depth,
                    )
                )
            )

    if background:
        output = base.joinpath(f"background.{suffix}")
        config = SvgenConfig(project="guild_background")
        variant = "black"
        if not output.is_file():
            tasks.append(
                asyncio.create_task(
                    logo_graphic(
                        output,
                        config,
                        variant,
                        fps,
                        canvas_width,
                        canvas_height,
                        compose=animated_background_config,
                        frame_data=background_frame_data_meta,
                        audio=audio,
                        filter_depth=2 * filter_depth,
                    )
                )
            )
        output = base.joinpath(f"background-vertical.{suffix}")
        if not output.is_file():
            tasks.append(
                asyncio.create_task(
                    logo_graphic(
                        output,
                        config,
                        f"{variant}-vertical",
                        fps,
                        canvas_height,
                        canvas_width,
                        compose=animated_background_config,
                        frame_data=background_frame_data_meta,
                        audio=audio,
                        filter_depth=2 * filter_depth,
                    )
                )
            )

    if tasks:
        await asyncio.gather(*tasks)

    return 0


async def waveform_webms_instrumental(app: AppInfo) -> int:
    """A developmental application."""

    base = app_videos_path(app)
    suffix = app.config_param("audio_suffix", "", strict=True)
    return await waveform_webms_audio(
        app, base.joinpath(f"instrumental.{suffix}")
    )


async def waveform_webms(app: AppInfo) -> int:
    """A developmental application."""

    return await waveform_webms_audio(
        app, await concatenate_audio(app), logo=True, background=True
    )
