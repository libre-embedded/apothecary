"""
A module implementing interfaces for WoW-related video projects.
"""

# built-in
import asyncio
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.obs.context import app_videos_path
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.animations.logo import corner_frame_data_meta
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.background import (
    animated_background_monochrome_config,
)


def irradiated_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        radius = 0.75 + ((volume - 0.5) / 8)

        return {
            "gradient_magnitude": volume,
            "r": f"{round(radius * 100)}%",
            "fx": f"{round((balance + 0.5) * 100)}%",
            "fy": f"{round((0.25 + (1.0 - volume)/2) * 100)}%",
        }

    return frame_data


async def irradiated_animations(app: AppInfo) -> int:
    """Create animations for irradiated music video."""

    path = app_videos_path(app)
    audio = path.joinpath(f"{path.name}_irradiated.wav")
    assert audio.is_file(), audio

    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)
    fps = app.config_param("fps", 0, strict=True)
    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)

    variant = (
        "yellow"
        if app.config_param("intro_variant", "", strict=True) == "16x9-circle"
        else "purple"
    )

    tasks = []

    output = path.joinpath("irradiated_background.webm")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild_background"),
                variant,
                fps,
                width,
                height,
                compose=animated_background_monochrome_config,
                frame_data=irradiated_frame_data_meta,
                audio=audio,
                filter_depth=3 * filter_depth,
            )
        )

    output = path.joinpath("irradiated_background-vertical.webm")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild_background"),
                f"{variant}-vertical",
                fps,
                height,
                width,
                compose=animated_background_monochrome_config,
                frame_data=irradiated_frame_data_meta,
                audio=audio,
                filter_depth=3 * filter_depth,
            )
        )

    logo_width = round(min(width, height) * 0.9)

    output = path.joinpath("irradiated_logo.webm")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild"),
                "purple" if variant == "yellow" else "yellow",
                fps,
                logo_width,
                logo_width,
                frame_data=corner_frame_data_meta,
                audio=audio,
                filter_depth=2 * filter_depth,
            )
        )

    await asyncio.gather(*tasks)

    return 0
