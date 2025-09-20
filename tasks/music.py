"""
A module implementing music-related interfaces.
"""

# built-in
import asyncio
from pathlib import Path
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.config import SvgenConfig
from tasks.audio import get_videos_dir
from tasks.svg import animated_border_config


def border_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        return {
            "opacity": volume,
            "gradient_magnitude": balance / 2,
        }

    return frame_data


def music_frame_data_meta(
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
            "opacity": volume,
            "gradient_magnitude": volume,
            "translation": {
                # this assumes canvas width and aspect ratio
                "dx": dx * 100.0,
                "dy": dy * 100.0,
            },
        }

    return frame_data


async def logo_dev(app: AppInfo) -> int:
    """Generate an outer-border animation from an audio track."""

    fps = app.config_param("fps", 0, strict=True)
    width = app.config_param("logo_width", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)
    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)

    # need to specify new animation impl (don't touch gradient mag)

    await asyncio.gather(
        *(
            logo_graphic(
                Path(f"{variant}.{suffix}"),
                SvgenConfig(project="guild"),
                variant,
                fps,
                width,
                width,
                filter_depth=filter_depth,
                # generating samples from test audio
                add_audio=True,
                frame_data=music_frame_data_meta,
            )
            for variant in ["circle-black", "circle-white"]
        )
    )

    return 0


async def logo(app: AppInfo) -> int:
    """Generate an outer-border animation from an audio track."""

    base = get_videos_dir(app)

    audio = base.joinpath(app.config_param("music", "", strict=True))
    base = audio.with_suffix("")

    fps = app.config_param("fps", 0, strict=True)

    suffix = app.config_param("animation_suffix", "", strict=True)

    logo_width = app.config_param("logo_width", 0, strict=True)
    logo_filter_depth = app.config_param(
        "animation_filter_depth", 0, strict=True
    )

    await asyncio.gather(
        # Generate main two logo variants.
        *(
            logo_graphic(
                base.with_name(base.name + f"-logo-{variant}.{suffix}"),
                SvgenConfig(project="guild"),
                variant,
                fps,
                logo_width,
                logo_width,
                filter_depth=logo_filter_depth,
                frame_data=music_frame_data_meta,
                audio=audio,
            )
            for variant in ["circle-black", "circle-white"]
        ),
    )

    return 0


async def outer_border(app: AppInfo) -> int:
    """Generate an outer-border animation from an audio track."""

    base = get_videos_dir(app)

    audio = base.joinpath(app.config_param("music", "", strict=True))
    base = audio.with_suffix("")

    fps = app.config_param("fps", 0, strict=True)

    suffix = app.config_param("animation_suffix", "", strict=True)

    # Generate border.
    await logo_graphic(
        base.with_suffix(f".{suffix}"),
        SvgenConfig(
            project=app.config_param("border_project", "", strict=True)
        ),
        app.config_param("border_variant", "", strict=True),
        fps,
        app.config_param("canvas_width", 0, strict=True),
        app.config_param("canvas_height", 0, strict=True),
        filter_depth=app.config_param("border_filter_depth", 0),
        audio=audio,
        logger=app.logger,
        compose=animated_border_config,
        frame_data=border_frame_data_meta,
        # can't get any lossless codec into webm, need to keep separate
        # add_audio=True,
    )

    return 0
