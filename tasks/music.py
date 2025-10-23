"""
A module implementing music-related interfaces.
"""

# built-in
import asyncio
from pathlib import Path
from typing import Any, Iterator

# third-party
from runtimepy.net.arbiter.info import AppInfo
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element

# internal
from apothecary.audio.sample import FrameDataStrategy, logo_graphic
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.background import gradient_background
from tasks.audio import get_videos_dir
from tasks.intro import app_videos_path
from tasks.svg import animated_border_config


def animated_background_config(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create logo elements."""

    defs, children = gradient_background(viewbox, config)
    yield Element(tag="defs", children=defs)
    yield from children


def background_frame_data_meta(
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
            "lightness_bias": volume,
            "r": f"{round(radius * 100)}%",
            "fx": f"{round((balance + 0.5) * 100)}%",
            "fy": f"{round((0.25 + (1.0 - volume)/2) * 100)}%",
        }

    return frame_data


def corner_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        dx = ((balance - 0.5) / 4) + (1 / 8)
        dy = -((volume - 0.5) / 4)

        return {
            "offset": 180 * balance,
            "scale": 0.5 + (volume / 2),
            "opacity": (2 / 3) + (volume / 3),
            "gradient_magnitude": volume,
            "translation": {
                # this assumes canvas width and aspect ratio
                "dx": dx * 32.0,
                "dy": dy * 32.0,
            },
        }

    return frame_data


async def music_video_backgrounds(app: AppInfo) -> int:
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
    variants = ["white", "black"]
    # variants = ["white"]
    # vocals = base.joinpath("vocals.wav")
    # if vocals.is_file():
    #     variants.append("black")

    # Background videos.
    for variant in variants:
        output = base.joinpath(f"background-{variant}.{suffix}")
        if not output.is_file():
            tasks.append(
                logo_graphic(
                    base.joinpath(f"background-{variant}.{suffix}"),
                    SvgenConfig(project="guild_background"),
                    variant,
                    fps,
                    width,
                    height,
                    compose=animated_background_config,
                    frame_data=background_frame_data_meta,
                    audio=instrumental,
                    add_audio=True,  # use pre-mixed audio
                    # need to get other animations in place (no opacity to
                    # background) and re-assess
                    filter_depth=4 * filter_depth,  # can be a bit flashy
                )
            )

        corner_length = 512  # could move to config

        # Animate these tracks the same.
        for name in ["bass", "keys"]:
            audio = base.joinpath(f"{name}.wav")
            output = base.joinpath(f"{name}-{variant}.{suffix}")
            if not output.is_file() and audio.is_file():
                tasks.append(
                    logo_graphic(
                        output,
                        SvgenConfig(project="guild"),
                        variant,
                        fps,
                        corner_length,
                        corner_length,
                        frame_data=corner_frame_data_meta,
                        audio=audio,
                        filter_depth=filter_depth,
                    )
                )

        # Mono for bottom corners.
        name = "drums"
        audio = base.joinpath(f"{name}.wav")
        output = base.joinpath(f"{name}-{variant}.{suffix}")
        if not output.is_file() and audio.is_file():
            pass

        center = base.joinpath(f"center-{variant}.{suffix}")
        if not center.is_file():
            center_length = width - (2 * corner_length)

            # swap in vocal track
            # if variant == "black":
            #     pass
            # else:
            #     pass

            tasks.append(
                logo_graphic(
                    center,
                    SvgenConfig(project="guild"),
                    variant,
                    fps,
                    center_length,
                    center_length,
                    frame_data=corner_frame_data_meta,
                    audio=instrumental,
                    filter_depth=filter_depth,
                )
            )

    await asyncio.gather(*tasks)

    return 0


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
            "opacity": volume_scalar,
            # only change from default
            "gradient_magnitude": volume,
            "translation": {
                # this assumes canvas width and aspect ratio
                "dx": dx * 100.0,
                "dy": dy * 100.0,
            },
        }

    return frame_data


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


def mono_logo_data(
    param: float, fps: int, flip_dx: bool = False
) -> dict[str, Any]:
    """Derive a frame's animation data for a mono logo animation."""

    # need to track iteration number to do a rotational velocity
    del fps

    # match stereo
    scalar = ((param - 0.5) / 2) + 0.5
    dx = (-1 if flip_dx else 1) * (param - 0.5) / 4
    dy = -((param - 0.5) / 4)

    return {
        "scale": scalar,
        "opacity": scalar,
        "gradient_magnitude": param,
        "translation": {
            # this assumes canvas width and aspect ratio
            "dx": dx * 100.0,
            "dy": dy * 100.0,
        },
    }


def left_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height

    def frame_data(param: float, _: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        data = mono_logo_data(param, fps, flip_dx=True)
        data["offset"] = (-90 * param) + 45
        return data

    return frame_data


def right_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height

    def frame_data(_: float, param: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        data = mono_logo_data(param, fps)
        data["offset"] = (90 * param) - 45
        return data

    return frame_data


async def logo_mono(app: AppInfo) -> int:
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

    base = get_videos_dir(app)

    audio = base.joinpath(app.config_param("music", "", strict=True))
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
        filter_depth=app.config_param(
            "animation_filter_depth", 0, strict=True
        ),
        audio=audio,
        logger=app.logger,
        compose=animated_border_config,
        frame_data=border_frame_data_meta,
        # can't get any lossless codec into webm, need to keep separate
        # add_audio=True,
    )

    return 0
