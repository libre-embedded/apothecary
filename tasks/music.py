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
from apothecary.svgen import DEFAULT_BACKGROUND, DEFAULT_FOREGROUND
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
from apothecary.svgen.symbols.background import (
    animated_background_config,
    animated_background_monochrome_config,
)
from apothecary.video.measure import count_frames
from tasks.album import waveform_webms, waveform_webms_audio
from tasks.audio import get_videos_dir
from tasks.wow import irradiated_frame_data_meta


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
        "opacity": param,  # (2 / 3) + (param / 3)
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


async def two_track_base(  # pylint: disable=too-many-locals
    app: AppInfo, kind: VideoType
) -> int:
    """Animate two-track video."""

    instrumental = "instrumental"
    audio_suffix = app.config_param("audio_suffix", "", strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    await asyncio.sleep(1)
    async with obs_film(app, kind=kind) as (film, prefix):
        scene_name = "two_track"
        await film.add_scene(scene_name, switch=True)

        fps = app.config_param("fps", 0, strict=True)
        animations = AnimationManager(
            fps,
            film,
            prefix,
            app_common_path(app),
            app_windows_common(app),
            scene_name,
        )
        sources = []

        canvas_width, canvas_height = kind.width_height(app)
        is_portrait = canvas_height > canvas_width

        source = "background"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene_name,
            local_file=f"{prefix}background"
            f"{'-vertical' if is_portrait else ''}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
        )
        sources.append(source)

        # Add ffts.
        async for source in add_fft_sources(
            film, scene_name, prefix, suffix, canvas_height, canvas_width
        ):
            sources.append(source)

        source = "logo"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene_name,
            local_file=f"{prefix}logo.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
        )
        logo_width = round(min(canvas_width, canvas_height) * 0.9)
        await film.set_transform(
            item_id,
            scene=scene_name,
            positionY=(canvas_height - logo_width) // 2,
            positionX=(canvas_width - logo_width) // 2,
            lock=True,
        )
        sources.append(source)

        # Add left and right channels.
        async for source in add_waveform_sources(
            film, scene_name, prefix, suffix, canvas_height, canvas_width
        ):
            sources.append(source)

        # add instrumental
        source = instrumental
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene_name,
            local_file=f"{prefix}{source}.{audio_suffix}",
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1],
        )
        sources.append(source)

        await film.pause_and_cursor(fps, *sources)

        color = app.config_param("fg_variant", DEFAULT_FOREGROUND)
        intro_variant = app.config_param(
            "intro_outro_variant",
            (
                color[:2]
                if color in (DEFAULT_BACKGROUND, DEFAULT_FOREGROUND)
                else color
            ),
        ).replace("16x9-", "")
        intro_outro_name = (
            f"{'9x16' if is_portrait else '16x9'}-{intro_variant}-2.{suffix}"
        )
        intro = animations.stage_source("intro", intro_outro_name)
        outro = animations.stage_source("outro", intro_outro_name)
        await animations.add_staged_sources()

        # Play all sources.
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


async def two_track_horizontal(
    app: AppInfo,
) -> int:
    """Create two-track videos."""
    return await two_track_base(app, VideoType.STANDARD)


async def two_track_vertical(
    app: AppInfo,
) -> int:
    """Create two-track videos."""
    return await two_track_base(app, VideoType.FULL_SHORT)


async def two_track_animations(app: AppInfo) -> int:
    """Animate two-track video."""

    base = app_videos_path(app)
    suffix = app.config_param("animation_suffix", "", strict=True)
    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)
    fps = app.config_param("fps", 0, strict=True)
    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)
    fg_variant = app.config_param("fg_variant", DEFAULT_FOREGROUND)
    bg_variant = app.config_param("bg_variant", DEFAULT_BACKGROUND)

    tasks = []

    background_kwargs: dict[str, Any] = {
        "compose": animated_background_monochrome_config,
        "frame_data": irradiated_frame_data_meta,
        "filter_depth": 2 * filter_depth,
    }
    if DEFAULT_FOREGROUND in (fg_variant, bg_variant):
        background_kwargs["compose"] = animated_background_config
        background_kwargs["frame_data"] = background_frame_data_meta

    output = base.joinpath(f"background.{suffix}")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild_background"),
                bg_variant,
                fps,
                width,
                height,
                audio=base.joinpath(
                    f"{app.config_param('background_track', '', strict=True)}"
                    ".wav"
                ),
                **background_kwargs,
            )
        )

    output = base.joinpath(f"background-vertical.{suffix}")
    if not output.is_file():
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild_background"),
                f"{bg_variant}-vertical",
                fps,
                height,
                width,
                audio=base.joinpath(
                    f"{app.config_param('background_track', '', strict=True)}"
                    ".wav"
                ),
                **background_kwargs,
            )
        )

    output = base.joinpath(f"logo.{suffix}")
    if not output.is_file():
        logo_width = round(min(width, height) * 0.9)
        tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project="guild"),
                fg_variant,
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

    # Waveform animations.
    assert (
        await waveform_webms_audio(
            app,
            base.joinpath("instrumental.wav"),
            variant=f"waveform-{fg_variant}",
        )
        == 0
    )

    return 0


# could hoist to config
MUSIC_LOGO_VARIANTS = [
    f"circle-{DEFAULT_BACKGROUND}",
    f"circle-{DEFAULT_FOREGROUND}",
]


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


# pylint: disable=too-many-locals,too-many-statements,too-many-branches
async def music_video_backgrounds(
    app: AppInfo,
) -> int:
    """Generate a background video for music videos."""

    base = app_videos_path(app)
    instrumental = base.joinpath("instrumental.wav")

    assert await waveform_webms(app) == 0

    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)
    fps = app.config_param("fps", 0, strict=True)
    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)
    has_vocals = app.config_param("has_vocals", True)
    vocals = base.joinpath("vocals.wav")
    vocal_mix = base.joinpath("vocal_mix.wav")

    tasks = []

    # Background videos.
    fg_variant = app.config_param("fg_variant", DEFAULT_FOREGROUND)
    bg_variant = app.config_param("bg_variant", DEFAULT_BACKGROUND)

    background_kwargs: dict[str, Any] = {
        "compose": animated_background_monochrome_config,
        "frame_data": irradiated_frame_data_meta,
        "filter_depth": 4 * filter_depth,
    }
    if DEFAULT_FOREGROUND in (fg_variant, bg_variant):
        background_kwargs["compose"] = animated_background_config
        background_kwargs["frame_data"] = background_frame_data_meta

    for variant in [fg_variant, bg_variant]:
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
                    dry_run=not has_vocals and variant == fg_variant,
                    audio=(
                        vocal_mix
                        if vocal_mix.is_file() and variant == bg_variant
                        else instrumental
                    ),
                    **background_kwargs,
                )
            )

        # For shorts.
        output = base.joinpath(f"background-{variant}-vertical.{suffix}")
        if not output.is_file() and app.config_param("do_vertical", True):
            tasks.append(
                logo_graphic(
                    output,
                    SvgenConfig(project="guild_background"),
                    variant + "-vertical",
                    fps,
                    height,
                    width,
                    dry_run=not has_vocals and variant == fg_variant,
                    audio=(
                        vocal_mix
                        if vocal_mix.is_file() and variant == bg_variant
                        else instrumental
                    ),
                    **background_kwargs,
                )
            )

        corner_length = 512  # could move to config

        guild_proj = SvgenConfig(project="guild")

        # Animate these tracks the same.
        for name in ["bass", "keys"]:
            audio = base.joinpath(
                f"{app.config_param(f'{name}_track_name', name)}.wav"
            )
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
                        dry_run=not has_vocals and variant == bg_variant,
                    )
                )

        # Mono for bottom corners.
        name = "drums"
        audio = base.joinpath(
            f"{app.config_param('drums_track_name', name)}.wav"
        )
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
                        dry_run=not has_vocals and variant == bg_variant,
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
                        dry_run=not has_vocals and variant == bg_variant,
                    )
                )

        center = base.joinpath(f"center-{variant}.{suffix}")
        if not center.is_file():
            center_length = width - (2 * corner_length)

            # Use vocals for white mask variant if present.
            audio = instrumental
            if vocals.is_file() and variant == fg_variant:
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
                    dry_run=not has_vocals and variant == bg_variant,
                )
            )

    if tasks:
        await asyncio.gather(*tasks)

    return 0
