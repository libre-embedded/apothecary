"""
A module implementing music-related interfaces.
"""

# built-in
import asyncio
from pathlib import Path
from typing import Any

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio import normalized_left_right_balance
from apothecary.audio.sample import FrameDataStrategy, logo_graphic
from apothecary.obs.context import app_videos_path
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.animations.border import animated_border_config
from apothecary.svgen.animations.logo import (
    background_frame_data_meta,
    border_frame_data_meta,
    corner_frame_data_meta,
    left_frame_data_meta,
    music_frame_data_meta,
    right_frame_data_meta,
)
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.background import animated_background_config
from tasks.audio import get_videos_dir


async def math_dev(app: AppInfo) -> int:
    """Generate a background video for music videos."""

    path = app_videos_path(app).joinpath("bass.wav")

    # was used to implement centered-mean normalization

    with WaveReader.from_path(path) as reader:
        data = normalized_left_right_balance(reader, 60)
        print(data)

    return 0


def music_video_mono_logo_data(
    param: float, fps: int, flip_dx: bool = False
) -> dict[str, Any]:
    """Derive a frame's animation data for a mono logo animation."""

    # need to track iteration number to do a rotational velocity
    del fps

    # need to tune / check these
    dx = (-1 if flip_dx else 1) * (param - 0.5) / 4
    dy = -((param - 0.5) / 4)

    return {
        "scale": 0.5 + (param / 2),
        "opacity": (2 / 3) + (param / 3),
        "gradient_magnitude": param,
        "translation": {
            # this assumes canvas width and aspect ratio
            "dx": dx * 32.0,
            "dy": dy * 32.0,
        },
    }


def music_video_left_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height

    def frame_data(param: float, _: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        data = music_video_mono_logo_data(param, fps)
        data["offset"] = (90 * param) - 45
        return data

    return frame_data


def music_video_right_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height

    def frame_data(_: float, param: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        data = music_video_mono_logo_data(param, fps, flip_dx=True)
        data["offset"] = (-90 * param) + 45
        return data

    return frame_data


async def two_track_animations(app: AppInfo) -> int:
    """Animate two-track video."""

    base = app_videos_path(app)
    suffix = app.config_param("animation_suffix", "", strict=True)
    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)
    fps = app.config_param("fps", 0, strict=True)
    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)
    variant = "black"

    tasks = []

    output = base.joinpath(f"background.{suffix}")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild_background"),
                variant,
                fps,
                width,
                height,
                compose=animated_background_config,
                frame_data=background_frame_data_meta,
                audio=base.joinpath(
                    f"{app.config_param('background_track', '', strict=True)}"
                    ".wav"
                ),
                filter_depth=2 * filter_depth,
            )
        )

    output = base.joinpath(f"background-vertical.{suffix}")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild_background"),
                f"{variant}-vertical",
                fps,
                height,
                width,
                compose=animated_background_config,
                frame_data=background_frame_data_meta,
                audio=base.joinpath(
                    f"{app.config_param('background_track', '', strict=True)}"
                    ".wav"
                ),
                filter_depth=2 * filter_depth,
            )
        )

    output = base.joinpath(f"logo.{suffix}")
    if not output.is_file():
        logo_width = round(min(width, height) * 0.9)
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild"),
                "white",
                fps,
                logo_width,
                logo_width,
                frame_data=corner_frame_data_meta,
                audio=base.joinpath(
                    f"{app.config_param('logo_track', '', strict=True)}.wav"
                ),
                filter_depth=filter_depth,
            )
        )

    await asyncio.gather(*tasks)

    return 0


async def music_video_backgrounds(  # pylint: disable=too-many-locals
    app: AppInfo,
) -> int:
    """Generate a background video for music videos."""

    base = app_videos_path(app)
    instrumental = base.joinpath("instrumental.wav")
    assert instrumental.is_file()

    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)
    fps = app.config_param("fps", 0, strict=True)
    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    tasks = []

    # Background videos.
    for variant in ["white", "black"]:
        output = base.joinpath(f"background-{variant}.{suffix}")
        if not output.is_file():
            tasks.append(
                logo_graphic(
                    output,
                    SvgenConfig(project="guild_background"),
                    variant,
                    fps,
                    width,
                    height,
                    compose=animated_background_config,
                    frame_data=background_frame_data_meta,
                    audio=instrumental,
                    filter_depth=4 * filter_depth,  # can be a bit flashy
                )
            )

        # For shorts.
        output = base.joinpath(f"background-{variant}-vertical.{suffix}")
        if not output.is_file():
            tasks.append(
                logo_graphic(
                    output,
                    SvgenConfig(project="guild_background"),
                    variant + "-vertical",
                    fps,
                    height,
                    width,
                    compose=animated_background_config,
                    frame_data=background_frame_data_meta,
                    audio=instrumental,
                    filter_depth=4 * filter_depth,  # can be a bit flashy
                )
            )

        corner_length = 512  # could move to config

        guild_proj = SvgenConfig(project="guild")

        # Animate these tracks the same.
        for name in ["bass", "keys"]:
            audio = base.joinpath(f"{name}.wav")
            output = base.joinpath(f"{name}-{variant}.{suffix}")
            if not output.is_file() and audio.is_file():
                tasks.append(
                    logo_graphic(
                        output,
                        guild_proj,
                        variant,
                        fps,
                        corner_length,
                        corner_length,
                        frame_data=corner_frame_data_meta,
                        audio=audio,
                        filter_depth=3 * filter_depth,
                    )
                )

        # Mono for bottom corners.
        name = "drums"
        audio = base.joinpath(f"{name}.wav")
        if audio.is_file():
            output = base.joinpath(f"{name}-left-{variant}.{suffix}")
            if not output.is_file():
                tasks.append(
                    logo_graphic(
                        output,
                        guild_proj,
                        variant,
                        fps,
                        corner_length,
                        corner_length,
                        frame_data=music_video_left_frame_data_meta,
                        audio=audio,
                        filter_depth=filter_depth,
                        strategy=FrameDataStrategy.LEFT_RIGHT,
                    )
                )
            output = base.joinpath(f"{name}-right-{variant}.{suffix}")
            if not output.is_file():
                tasks.append(
                    logo_graphic(
                        output,
                        guild_proj,
                        variant,
                        fps,
                        corner_length,
                        corner_length,
                        frame_data=music_video_right_frame_data_meta,
                        audio=audio,
                        filter_depth=filter_depth,
                        strategy=FrameDataStrategy.LEFT_RIGHT,
                    )
                )

        center = base.joinpath(f"center-{variant}.{suffix}")
        if not center.is_file():
            center_length = width - (2 * corner_length)

            # Use vocals for white mask variant if present.
            audio = instrumental
            vocals = base.joinpath("vocals.wav")
            if vocals.is_file() and variant == "white":
                audio = vocals

            tasks.append(
                logo_graphic(
                    center,
                    guild_proj,
                    variant,
                    fps,
                    center_length,
                    center_length,
                    frame_data=corner_frame_data_meta,
                    audio=audio,
                    filter_depth=2 * filter_depth,
                )
            )

    await asyncio.gather(*tasks)

    return 0


# could hoist to config
MUSIC_LOGO_VARIANTS = ["circle-black", "circle-white"]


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
            for variant in MUSIC_LOGO_VARIANTS
        )
    )

    return 0


async def logo_mono(app: AppInfo) -> int:
    """Generate an outer-border animation from an audio track."""

    audio = get_videos_dir(app).joinpath(
        app.config_param("music", "", strict=True)
    )
    assert audio.is_file(), audio
    base = audio.with_suffix("")

    fps = app.config_param("fps", 0, strict=True)

    suffix = app.config_param("animation_suffix", "", strict=True)

    logo_width = app.config_param("logo_width", 0, strict=True)
    logo_filter_depth = app.config_param(
        "animation_filter_depth", 0, strict=True
    )

    # for logo graphic:
    logo_project = app.config_param("logo_project", "", strict=True)
    await asyncio.gather(
        # Generate main two logo variants.
        *(
            logo_graphic(
                base.with_name(base.name + f"-logo-left-{variant}.{suffix}"),
                SvgenConfig(project=logo_project),
                variant,
                fps,
                logo_width,
                logo_width,
                filter_depth=logo_filter_depth,
                frame_data=left_frame_data_meta,
                audio=audio,
                strategy=FrameDataStrategy.LEFT_RIGHT,
            )
            for variant in MUSIC_LOGO_VARIANTS
        ),
        *(
            logo_graphic(
                base.with_name(base.name + f"-logo-right-{variant}.{suffix}"),
                SvgenConfig(project=logo_project),
                variant,
                fps,
                logo_width,
                logo_width,
                filter_depth=logo_filter_depth,
                frame_data=right_frame_data_meta,
                audio=audio,
                strategy=FrameDataStrategy.LEFT_RIGHT,
            )
            for variant in MUSIC_LOGO_VARIANTS
        ),
    )

    return 0


async def logo(app: AppInfo) -> int:
    """Generate logo animations."""

    audio = get_videos_dir(app).joinpath(
        app.config_param("music", "", strict=True)
    )
    assert audio.is_file(), audio

    base = audio.with_suffix("")

    fps = app.config_param("fps", 0, strict=True)

    suffix = app.config_param("animation_suffix", "", strict=True)

    logo_width = app.config_param("logo_width", 0, strict=True)
    logo_filter_depth = app.config_param(
        "animation_filter_depth", 0, strict=True
    )

    logo_project = app.config_param("logo_project", "", strict=True)
    await asyncio.gather(
        # Generate main two logo variants.
        *(
            logo_graphic(
                base.with_name(base.name + f"-logo-{variant}.{suffix}"),
                SvgenConfig(project=logo_project),
                variant,
                fps,
                logo_width,
                logo_width,
                filter_depth=logo_filter_depth,
                frame_data=music_frame_data_meta,
                audio=audio,
            )
            for variant in MUSIC_LOGO_VARIANTS
        ),
    )

    return 0


async def outer_border(app: AppInfo) -> int:
    """Generate an outer-border animation from an audio track."""

    audio = get_videos_dir(app).joinpath(
        app.config_param("music", "", strict=True)
    )
    assert audio.is_file(), audio

    base = audio.with_suffix("")

    fps = app.config_param("fps", 0, strict=True)

    suffix = app.config_param("animation_suffix", "", strict=True)
    project = SvgenConfig(
        project=app.config_param("border_project", "", strict=True)
    )
    variant = app.config_param("border_variant", "", strict=True)
    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)
    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)

    tasks = []
    output = base.with_suffix(f".{suffix}")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                project,
                variant,
                fps,
                width,
                height,
                filter_depth=filter_depth,
                audio=audio,
                logger=app.logger,
                compose=animated_border_config,
                frame_data=border_frame_data_meta,
            )
        )

    output = base.with_name(f"{base.name}-half.{suffix}")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                project,
                variant + "-half",
                fps,
                width // 2,  # for shorts
                height,
                filter_depth=filter_depth,
                audio=audio,
                logger=app.logger,
                compose=animated_border_config,
                frame_data=border_frame_data_meta,
            )
        )

    # Generate borders.
    await asyncio.gather(*tasks)

    return 0
