"""
A module implementing album-related tasks.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack
from pathlib import Path
from typing import Any, Iterator

# third-party
from runtimepy.net.arbiter.info import AppInfo
from svgen.attribute.viewbox import ViewBox
from svgen.cartesian.mutate import Translation
from svgen.cartesian.point import Point
from svgen.element import Element
from svgen.element.path import PathBuilder, PathCmd
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command
from vcorelib.paths.context import tempfile

# internal
from apothecary.audio.sample import FrameDataStrategy, logo_graphic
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


def normalize_int16(value: int, height: int) -> float:
    """Get a normalized y coordinate for a 16-bit sample value."""

    return value / height + (height // 2)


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

    # Initial position.
    curr_y = normalize_int16(points[0], height)
    builder.point(Point(y=curr_y), PathCmd.MOVE)
    prev_y = curr_y
    for point in points[1:]:
        curr_y = normalize_int16(point, height)
        builder.translation(
            Translation(dx=1, dy=curr_y - prev_y), PathCmd.LINE
        )
        prev_y = curr_y

    yield builder.path(
        stroke="white",
        fill="none",
        attrib={"stroke-width": 24, "stroke-opacity": 0.33},
    )

    # place min and max text for debugging


def waveform_config_left(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create a path for the waveform."""

    yield from waveform_config_raw(viewbox, config, "left")


def waveform_config_right(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create a path for the waveform."""

    yield from waveform_config_raw(viewbox, config, "right")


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

    async with AsyncExitStack() as stack:
        film = ObsFilm(stack, app.single(kind=ObsWebsocketConnection))
        print(await film.get_transform(43, scene="WoW"))

        await asyncio.sleep(2)

    # await app.stop.wait()

    return 0


async def album_base(  # pylint: disable=too-many-locals,too-many-statements
    app: AppInfo,
    kind: VideoType,
) -> int:
    """Create animations for irradiated music video."""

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
        if is_portrait:
            await film.set_transform(
                item_id,
                scene=scene,
                width=canvas_width,
                scaleX=1.35,
                lock=True,
            )
        else:
            await film.set_transform(
                item_id,
                scene=scene,
                width=canvas_height,
                rotation=90,
                scaleX=1.35,
                positionX=474,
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
        if is_portrait:
            await film.set_transform(
                item_id,
                scene=scene,
                width=canvas_width,
                scaleX=1.35,
                lock=True,
            )
        else:
            await film.set_transform(
                item_id,
                scene=scene,
                width=canvas_height,
                rotation=90,
                scaleX=1.35,
                positionX=canvas_width,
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


async def waveform_webms(app: AppInfo) -> int:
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

    audio = await concatenate_audio(app)

    tasks = []

    suffix = app.config_param("animation_suffix", "", strict=True)
    output = base.joinpath(f"left.{suffix}")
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
                dry_run=output.is_file(),
            )
        )
    )

    output = base.joinpath(f"right.{suffix}")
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
                dry_run=output.is_file(),
            )
        )
    )

    # logo
    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)
    output = base.joinpath(f"logo.{suffix}")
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
                dry_run=output.is_file(),
            )
        )
    )

    # background
    output = base.joinpath(f"background.{suffix}")
    config = SvgenConfig(project="guild_background")
    variant = "black"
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
                dry_run=output.is_file(),
            )
        )
    )
    output = base.joinpath(f"background-vertical.{suffix}")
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
                dry_run=output.is_file(),
            )
        )
    )

    await asyncio.gather(*tasks)

    return 0
