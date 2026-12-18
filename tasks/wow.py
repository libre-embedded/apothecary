"""
A module implementing interfaces for WoW-related video projects.
"""

# built-in
import asyncio
from os import linesep
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.asyncio.cli import run_command

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.obs.animations import AnimationManager
from apothecary.obs.context import (
    app_common_path,
    app_videos_path,
    app_windows_common,
    obs_film,
)
from apothecary.obs.fft import add_fft_sources, add_waveform_sources
from apothecary.obs.film import RESTART
from apothecary.obs.settings import VideoType
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.animations.logo import (
    background_frame_data_meta,
    corner_frame_data_meta,
)
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.background import (
    animated_background_config,
    animated_background_monochrome_config,
)
from apothecary.video import VIDEO_SUFFIX
from apothecary.video.measure import count_frames
from apothecary.youtube import MAX_SHORT_S, async_thumbnail, async_upload
from tasks.album import waveform_webms_audio
from tasks.publish import (
    DEFAULT_DESCRIPTION,
    DEFAULT_KEYWORDS,
    MUSIC_KEYWORDS,
    youtube_url,
)
from tasks.thumbnail import music_thumbnails, thumbnail_base


async def irradiated_full(app: AppInfo) -> int:
    """Run full irradiated video flow."""

    assert await irradiated_animations(app) == 0
    assert await irradiated_horizontal(app) == 0
    assert await irradiated_vertical(app) == 0
    assert await irradiated_upscale(app) == 0
    assert await irradiated_upload(app) == 0

    return 0


async def irradiated_thumbnail(app: AppInfo) -> int:
    """Create thumbnail for irradiated video."""

    await thumbnail_base(
        app,
        app.config_param("irradiated_thumbnail_variant", "16x9-wh"),
        color=app.config_param("irradiated_thumbnail_color", "GhostWhite"),
        clean=True,
    )

    return 0


async def two_track_upload(app: AppInfo) -> int:
    """Perform YouTube upload."""

    cuts = app_videos_path(app).joinpath("cuts")

    base = app.config_param("youtube_name", "", strict=True)
    desc = app.config_param("youtube_description", DEFAULT_DESCRIPTION)

    keywords = app.config_param("youtube_keywords", [], strict=True)
    keywords.extend(MUSIC_KEYWORDS.copy())
    keywords.extend(DEFAULT_KEYWORDS.copy())

    results: dict[str, dict[str, Any]] = {}
    for name, title in {
        "irradiated_short": f"{base} ||",
        "irradiated_main": f"{base} =",
    }.items():
        path = cuts.joinpath(f"{name}{VIDEO_SUFFIX}")
        assert path.is_file(), path

        desc_parts = [desc]

        if name == "irradiated_main":
            desc_parts.append(
                youtube_url(results["irradiated_short"]["id"], short=True)
            )

        results[name] = await async_upload(
            path,
            title,
            (linesep + linesep).join(desc_parts),
            *keywords,
            music=True,
        )

    assert await music_thumbnails(app) == 0
    await async_thumbnail(
        app_videos_path(app).joinpath("thumbnail", "variant0.png"),
        results["irradiated_main"]["id"],
    )

    return 0


async def irradiated_upload(app: AppInfo) -> int:
    """Perform YouTube upload."""

    cuts = app_videos_path(app).joinpath("cuts")

    base = app.config_param("youtube_name", "", strict=True)
    desc = app.config_param("youtube_description", DEFAULT_DESCRIPTION)

    keywords = app.config_param("youtube_keywords", [], strict=True)
    keywords.extend(MUSIC_KEYWORDS.copy())
    keywords.extend(DEFAULT_KEYWORDS.copy())

    name_suffix = app.config_param("youtube_name_suffix", " Irradiated")
    videos = {
        "irradiated_short": f"{base} ||{name_suffix}",
        "irradiated_main": f"{base} ={name_suffix}",
    }

    results: dict[str, dict[str, Any]] = {}
    for name, title in videos.items():
        path = cuts.joinpath(f"{name}{VIDEO_SUFFIX}")
        assert path.is_file(), path

        desc_parts = [desc]

        if name == "irradiated_main":
            desc_parts.append(
                youtube_url(results["irradiated_short"]["id"], short=True)
            )

        results[name] = await async_upload(
            path,
            title,
            (linesep + linesep).join(desc_parts),
            *keywords,
            music=True,
        )

    assert await irradiated_thumbnail(app) == 0
    await async_thumbnail(
        app_videos_path(app).joinpath("thumbnail", "variant0.png"),
        results["irradiated_main"]["id"],
    )

    return 0


async def irradiated_upscale(app: AppInfo) -> int:
    """Perform 4k upscale."""

    proj_dir = app_videos_path(app)
    raw = sorted(list(proj_dir.joinpath("recordings").iterdir())[-2:])
    assert len(raw) == 2

    width = app.config_param("canvas_width", 0, strict=True) * 2
    height = app.config_param("canvas_height", 0, strict=True) * 2

    tasks = []

    out_dir = proj_dir.joinpath("cuts")
    out_dir.mkdir(parents=True, exist_ok=True)

    output = out_dir.joinpath(f"irradiated_main{VIDEO_SUFFIX}")
    if not output.is_file():
        tasks.append(
            run_command(
                app.logger,
                "ffmpeg",
                "-i",
                str(raw[0]),
                "-vf",
                f"scale={width}x{height}",
                "-lossless",
                "1",
                "-c:v",
                "utvideo",
                "-c:a",
                "copy",
                str(output),
            )
        )

    output = out_dir.joinpath(f"irradiated_short{VIDEO_SUFFIX}")
    if not output.is_file():
        tasks.append(
            run_command(
                app.logger,
                "ffmpeg",
                "-i",
                str(raw[1]),
                "-vf",
                f"scale={height}x{width}",
                "-lossless",
                "1",
                "-c:v",
                "utvideo",
                "-c:a",
                "copy",
                str(output),
            )
        )

    if tasks:
        await asyncio.gather(*tasks)

    return 0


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

        # Add ffts.
        async for source in add_fft_sources(
            film, scene, prefix, suffix, canvas_height, canvas_width
        ):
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

        # Add left and right channels.
        async for source in add_waveform_sources(
            film, scene, prefix, suffix, canvas_height, canvas_width
        ):
            sources.append(source)

        await film.pause_and_cursor(fps, *sources)

        # could hoist '2' variant to param at some point
        intro_variant = app.config_param("intro_variant", "wh").replace(
            "16x9-", ""
        )
        outro_variant = app.config_param(
            "outro_variant", intro_variant
        ).replace("16x9-", "")
        intro_name = (
            f"{'9x16' if is_portrait else '16x9'}-{intro_variant}-2.{suffix}"
        )
        outro_name = (
            f"{'9x16' if is_portrait else '16x9'}-{outro_variant}-2.{suffix}"
        )
        intro = animations.stage_source("intro", intro_name)
        outro = animations.stage_source("outro", outro_name)
        await animations.add_staged_sources()

        # Play animations and audio.
        animations.builder.source_action(*sources)

        num_frames = await count_frames(
            app_videos_path(app).joinpath(f"irradiated_logo.{suffix}")
        )
        truncate_frames = 0

        # Shorts may need to be truncated.
        if is_portrait:
            while num_frames > (MAX_SHORT_S - 1) * fps:
                truncate_frames += 1
                num_frames -= 1

        # Add sleep.
        animations.builder.sleep(truncate_frames)

        with animations.builder.recording():
            animations.builder.source_action(intro, action=RESTART)

            outro_count = animations.counts["outro"][outro_name]

            animations.builder.sleep(num_frames - outro_count)
            animations.builder.source_action(outro, action=RESTART)
            animations.builder.sleep(outro_count)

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


def variant_info(app: AppInfo) -> tuple[str, str]:
    """Get variant and logo variant for the configured project."""

    fg_variant = app.config_param("fg_variant", "")
    bg_variant = app.config_param("bg_variant", "")
    if fg_variant and bg_variant:
        return bg_variant, fg_variant

    if app.config_param("grayscale", False):
        variant = "black"
        logo_variant = "white"
    elif app.config_param("is_cod", False):
        variant = "blue"
        logo_variant = "red"
    elif app.config_param("is_jupiter", False):
        variant = "jovianbg"
        logo_variant = "jovianfg"
    else:
        variant = (
            "yellow"
            if app.config_param("intro_variant", "", strict=True)
            == "16x9-circle"
            else "purple"
        )
        logo_variant = "purple" if variant == "yellow" else "yellow"

    return variant, logo_variant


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

    background_kwargs = {
        "compose": animated_background_monochrome_config,
        "frame_data": irradiated_frame_data_meta,
        "filter_depth": 2 * filter_depth,
        "audio": audio,
    }
    if app.config_param("grayscale", False):
        background_kwargs["compose"] = animated_background_config
        background_kwargs["frame_data"] = background_frame_data_meta

    variant, logo_variant = variant_info(app)

    assert (
        await waveform_webms_audio(
            app, audio, variant=f"waveform-{logo_variant}"
        )
        == 0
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
                **background_kwargs,  # type: ignore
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
                **background_kwargs,  # type: ignore
            )
        )

    logo_width = round(min(width, height) * 0.9)

    output = path.joinpath(f"irradiated_logo.{suffix}")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild"),
                logo_variant,
                fps,
                logo_width,
                logo_width,
                frame_data=corner_frame_data_meta,
                audio=audio,
                filter_depth=filter_depth,
            )
        )

    await asyncio.gather(*tasks)

    return 0
