"""
A module implementing album-related tasks.
"""

# built-in
import asyncio
from pathlib import Path
from typing import Any, Iterator

# third-party
from runtimepy.net.arbiter.info import AppInfo
from svgen.attribute.viewbox import ViewBox
from svgen.cartesian.mutate import Translation
from svgen.cartesian.point import Point
from svgen.element import Element
from svgen.element.path import PathBuilder, PathCmd

# internal
from apothecary.audio.sample import FrameDataStrategy, logo_graphic
from apothecary.obs.context import app_videos_path
from apothecary.obs.settings import VideoType
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.animations.logo import (
    background_frame_data_meta,
    corner_frame_data_meta,
)
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.background import animated_background_config


async def concatenate_audio(app: AppInfo) -> Path:
    """A developmental application."""

    base_path = app_videos_path(app)
    suffix = app.config_param("audio_suffix", "", strict=True)

    concatenated = base_path.joinpath(f"concatenated.{suffix}")
    if not concatenated.is_file():
        pass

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
        attrib={"stroke-width": 24, "stroke-opacity": 0.5},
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


async def setup_obs(app: AppInfo) -> int:
    """A developmental application."""

    del app

    # intro/outro + logo, background, left, right

    # fft ? (for each channel?)

    return 0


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

    # remove this
    audio = None  # type: ignore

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
