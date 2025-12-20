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
from apothecary.obs.animations import AnimationManager
from apothecary.obs.context import (
    app_common_path,
    app_videos_path,
    app_windows_common,
    obs_film,
)
from apothecary.obs.settings import VideoType
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.animations.logo import corner_frame_data_meta
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.background import (
    animated_background_monochrome_config,
)
from apothecary.video.measure import count_frames


async def irradiated_base(  # pylint: disable=too-many-locals
    app: AppInfo,
    kind: VideoType,
) -> int:
    """Create animations for irradiated music video."""

    async with obs_film(app, kind=kind) as (film, prefix):
        canvas_width, canvas_height = kind.width_height(app)
        is_portrait = canvas_height > canvas_width

        scene = f"Irradiated {'Short' if is_portrait else 'Video'}"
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
        audio = path.joinpath(f"{path.name}_irradiated.wav")
        source = "audio"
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
            local_file=prefix + "irradiated_background"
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
            local_file=prefix + f"irradiated_logo.{suffix}",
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

        await film.pause_and_cursor(fps, *sources)

        animations.builder.record_action(True)
        animations.builder.source_action(*sources)
        animations.builder.sleep(
            await count_frames(
                app_videos_path(app).joinpath(f"irradiated_logo.{suffix}")
            )
        )
        animations.builder.record_action(False)

        # just needs intro/outro animation handling
        await animations.film.conn.batch(*animations.builder.build())

    return 0


async def irradiated_horizontal(app: AppInfo) -> int:
    """Create animations for irradiated music video."""
    return await irradiated_base(app, VideoType.STANDARD)


async def irradiated_vertical(app: AppInfo) -> int:
    """Create animations for irradiated music video."""
    return await irradiated_base(app, VideoType.FULL_SHORT)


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
    suffix = app.config_param("animation_suffix", "", strict=True)
    fps = app.config_param("fps", 0, strict=True)
    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)

    variant = (
        "yellow"
        if app.config_param("intro_variant", "", strict=True) == "16x9-circle"
        else "purple"
    )

    tasks = []

    output = path.joinpath(f"irradiated_background.{suffix}")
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

    output = path.joinpath(f"irradiated_background-vertical.{suffix}")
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

    output = path.joinpath(f"irradiated_logo.{suffix}")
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
