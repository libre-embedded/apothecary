# pylint: disable=too-many-lines

"""
A module implementing interfaces for recording YouTube shorts.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.io import ARBITER

# internal
from apothecary.audio.config import game_volume
from apothecary.gak.obs import (
    BORDER_PX,
    CROP_KWARGS,
    DEFAULT_DPS,
    DEFAULT_HEALER,
    DEFAULT_LAYOUT_WIDTH,
    OPACITY,
    X_OFFSET,
)
from apothecary.gak.tasks import action_time_s, generate_intro_outro
from apothecary.obs import (
    ObsActions,
    build_media_input_action,
    fsleep,
    sleep_frames,
)
from apothecary.obs.context import (
    app_common_path,
    app_videos_path,
    app_windows_common,
    obs_film,
    recording_scope,
)
from apothecary.obs.fft import add_fft_sources, add_waveform_sources
from apothecary.obs.film import PLAY
from apothecary.obs.settings import VideoType
from apothecary.obs.time import ObsActionBuilder
from apothecary.svgen import DEFAULT_BACKGROUND, DEFAULT_FOREGROUND
from apothecary.video.measure import count_frames
from apothecary.youtube import MAX_SHORT_S
from tasks.music import music_video_backgrounds
from tasks.obs import handle_inner_transitions
from tasks.publish import upload_youtube_music, upscale_4k_music

# pylint: disable=too-many-statements, too-many-locals


async def instrumental_base(app: AppInfo, kind: VideoType) -> int:
    """Record a YouTube short with OBS."""

    async with obs_film(app, kind=kind) as (film, asset_prefix):
        canvas_width, canvas_height = kind.width_height(app)
        is_portrait = canvas_height > canvas_width

        scene = f"Instrumental {'Short' if is_portrait else 'Video'}"
        await film.add_scene(scene, switch=True)

        sources = []

        has_vocals = app.config_param("has_vocals", True, strict=True)
        suffix = app.config_param("animation_suffix", "", strict=True)

        fg_variant = app.config_param("fg_variant", DEFAULT_FOREGROUND)
        bg_variant = app.config_param("bg_variant", DEFAULT_BACKGROUND)

        color = bg_variant if has_vocals else fg_variant
        background_color = fg_variant if has_vocals else bg_variant

        # Background.
        source = f"{scene} Background"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}background-{background_color}"
            f"{'-vertical' if is_portrait else ''}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )
        sources.append(source)

        # Add ffts.
        async for source in add_fft_sources(
            film, scene, asset_prefix, suffix, canvas_height, canvas_width
        ):
            sources.append(source)

        corner_length = 512
        center_length = max(canvas_height, canvas_width) - (2 * corner_length)

        # Drums (bottom).
        source = f"{scene} Drums Left"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}drums-left-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionY=canvas_height - corner_length,
            lock=True,
        )
        sources.append(source)
        source = f"{scene} Drums Right"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}drums-right-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionY=canvas_height - corner_length,
            positionX=canvas_width - corner_length,
            lock=True,
        )
        sources.append(source)

        # Bass (upper-left).
        source = f"{scene} Bass"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}bass-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )
        sources.append(source)

        # Treble (upper-right).
        source = f"{scene} Keys"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}keys-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionX=canvas_width - corner_length,
            lock=True,
        )
        sources.append(source)

        # Center.
        source = f"{scene} Center"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}center-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionY=(
                corner_length
                if is_portrait
                else (canvas_height - center_length) // 2
            ),
            positionX=(
                (canvas_width - center_length) // 2
                if is_portrait
                else corner_length
            ),
            lock=True,
        )
        sources.append(source)

        # Add left and right channels.
        async for source in add_waveform_sources(
            film,
            scene,
            asset_prefix,
            suffix,
            canvas_height,
            canvas_width,
            ext_x_offset=(
                8
                if is_portrait
                else 48 + ((canvas_width - center_length) // 4)
            ),
        ):
            sources.append(source)

        # Music.
        track = "instrumental.wav"
        source = f"{scene} Music"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{track}",
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1],
        )
        sources.append(source)

        # could hoist '2' variant to param at some point
        # "intro_variant"
        intro_variant = app.config_param(
            "outro_variant",
            (
                color[:2]
                if color in (DEFAULT_BACKGROUND, DEFAULT_FOREGROUND)
                else color
            ),
        ).replace("16x9-", "")
        intro_name = (
            f"{'9x16' if is_portrait else '16x9'}-{intro_variant}-2.{suffix}"
        )
        # outro_variant = app.config_param(
        #     "outro_variant", intro_variant
        # ).replace("16x9-", "")
        # outro_name = (
        #     f"{'9x16' if is_portrait else '16x9'}-{outro_variant}-2.{suffix}"
        # )
        outro_name = intro_name

        source = "Intro Animation"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=app_windows_common(app, "intro") + intro_name,
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        sources.append(source)

        outro_source = "Outro Animation"
        await film.create_input(
            outro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=app_windows_common(app, "outro") + outro_name,
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )

        # Pause and reset everything.
        fps = app.config_param("fps", 0, strict=True)
        await film.pause_and_cursor(fps, *sources, outro_source)

        actions: ObsActions = []
        with recording_scope(actions):
            actions.extend(
                [build_media_input_action(PLAY, name=x)[1] for x in sources]
            )

            num_frames = await count_frames(
                app_videos_path(app).joinpath(f"center-{color}.{suffix}")
            )

            duration_s = num_frames / fps
            assert not is_portrait or duration_s <= MAX_SHORT_S, duration_s

            builder = ObsActionBuilder(fps)

            outro_frames: int = ARBITER.decode(  # type: ignore
                app_common_path(app, "outro", "frame_counts.yaml"),
                require_success=True,
            ).data[outro_name]

            builder.sleep(num_frames - outro_frames)
            builder.source_action(outro_source)

            actions.extend(builder.build(pad_to_s=duration_s))

        # Record movie.
        await film.conn.batch(
            sleep_frames(fps)[1], *actions, sleep_frames(fps)[1]
        )

    return 0


async def instrumental_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""
    return await instrumental_base(app, VideoType.FULL_SHORT)


async def instrumental_full(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""
    return await instrumental_base(app, VideoType.STANDARD)


async def vocals_base(app: AppInfo, kind: VideoType) -> int:
    """Record a YouTube short with OBS."""

    async with obs_film(app, kind=kind) as (film, asset_prefix):
        canvas_width, canvas_height = kind.width_height(app)
        is_portrait = canvas_height > canvas_width

        scene = f"Vocal {'Short' if is_portrait else 'Video'}"
        await film.add_scene(scene, switch=True)

        sources = []

        suffix = app.config_param("animation_suffix", "", strict=True)

        # Background.
        source = f"{scene} Background"

        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}background"
            f"-{app.config_param('bg_variant', DEFAULT_BACKGROUND)}"
            f"{'-vertical' if is_portrait else ''}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )
        sources.append(source)

        # Add ffts.
        async for source in add_fft_sources(
            film,
            scene,
            asset_prefix,
            suffix,
            canvas_height,
            canvas_width,
            name_suffix="-vocal_mix",
        ):
            sources.append(source)

        corner_length = 512
        center_length = max(canvas_height, canvas_width) - (2 * corner_length)
        color = app.config_param("fg_variant", DEFAULT_FOREGROUND)

        # Drums (bottom).
        source = f"{scene} Drums Left"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}drums-left-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionY=canvas_height - corner_length,
            lock=True,
        )
        sources.append(source)
        source = f"{scene} Drums Right"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}drums-right-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionY=canvas_height - corner_length,
            positionX=canvas_width - corner_length,
            lock=True,
        )
        sources.append(source)

        # Bass (upper-left).
        source = f"{scene} Bass"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}bass-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )
        sources.append(source)

        # Treble (upper-right).
        source = f"{scene} Keys"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}keys-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionX=canvas_width - corner_length,
            lock=True,
        )
        sources.append(source)

        # Center.
        source = f"{scene} Center"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}center-{color}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionY=(
                corner_length
                if is_portrait
                else (canvas_height - center_length) // 2
            ),
            positionX=(
                (canvas_width - center_length) // 2
                if is_portrait
                else corner_length
            ),
            lock=True,
        )
        sources.append(source)

        # Add left and right channels.
        async for source in add_waveform_sources(
            film,
            scene,
            asset_prefix,
            suffix,
            canvas_height,
            canvas_width,
            ext_x_offset=(
                8
                if is_portrait
                else 48 + ((canvas_width - center_length) // 4)
            ),
            name_suffix="-vocal_mix",
        ):
            sources.append(source)

        # Music.
        track = "vocal_mix.wav"
        source = f"{scene} Music"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{track}",
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1],
        )
        sources.append(source)

        # could hoist '2' variant to param at some point
        source = "Intro Animation"
        color_str = app.config_param(
            "intro_variant",
            (
                color[:2]
                if color in (DEFAULT_BACKGROUND, DEFAULT_FOREGROUND)
                else color
            ),
        ).replace("16x9-", "")
        intro_outro_name = (
            f"{'9x16' if is_portrait else '16x9'}-{color_str}-2.{suffix}"
        )
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=app_windows_common(app, "intro") + intro_outro_name,
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        sources.append(source)

        outro_source = "Outro Animation"
        await film.create_input(
            outro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=app_windows_common(app, "outro") + intro_outro_name,
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )

        # Pause and reset everything.
        fps = app.config_param("fps", 0, strict=True)
        await film.pause_and_cursor(fps, *sources)

        actions: ObsActions = []
        with recording_scope(actions):
            actions.extend(
                [build_media_input_action(PLAY, name=x)[1] for x in sources]
            )

            num_frames = await count_frames(
                app_videos_path(app).joinpath(f"center-{color}.{suffix}")
            )

            duration_s = num_frames / fps
            assert not is_portrait or duration_s <= MAX_SHORT_S, duration_s

            builder = ObsActionBuilder(fps)

            outro_frames: int = ARBITER.decode(  # type: ignore
                app_common_path(app, "outro", "frame_counts.yaml"),
                require_success=True,
            ).data[intro_outro_name]

            builder.sleep(num_frames - outro_frames)
            builder.source_action(outro_source)

            actions.extend(builder.build(pad_to_s=duration_s))

        # Record movie.
        await film.conn.batch(
            sleep_frames(fps)[1], *actions, sleep_frames(fps)[1]
        )

    return 0


async def vocals_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""
    return await vocals_base(app, VideoType.FULL_SHORT)


async def vocals_full(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""
    return await vocals_base(app, VideoType.STANDARD)


async def produce_track(app: AppInfo) -> int:
    """Produce a full track."""

    # Animate.
    assert await music_video_backgrounds(app) == 0

    # Record.
    assert await instrumental_full(app) == 0
    assert await instrumental_short(app) == 0
    if app.config_param("has_vocals", True, strict=True):
        assert await vocals_full(app) == 0
        assert await vocals_short(app) == 0

    # Upscale and upload.
    assert await upscale_4k_music(app) == 0
    return await upload_youtube_music(app)


async def healer_short(
    app: AppInfo,
) -> int:
    """Record a YouTube short with OBS."""

    async with obs_film(app, kind=VideoType.HALF_SHORT) as (
        film,
        asset_prefix,
    ):
        scene = "Healer Short"
        await film.add_scene(scene, switch=True)

        main_sources = []
        intro_sources: list[str] = []

        suffix = app.config_param("animation_suffix", "", strict=True)

        # Main video.
        source = f"{scene} Main"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_HEALER}.avi",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1],
            volume=game_volume(app),
        )
        await film.set_transform(
            item_id, scene=scene, lock=True, cropLeft=480, cropRight=480
        )
        main_sources.append(source)

        # Border from game audio.
        source = f"{scene} Game Border"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_HEALER}_half.{suffix}",
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        main_sources.append(source)

        source = f"{scene} Audio Logo"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_HEALER}_circle.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        main_sources.append(source)
        await film.set_transform(
            item_id,
            scene=scene,
            lock=True,
            positionX=(1920 // 2) - (256 + BORDER_PX),
            positionY=BORDER_PX,
        )

        music = app_videos_path(app).joinpath(app.config_param("music", ""))
        if music and music.is_file():
            prefix = f"{asset_prefix}{music.with_suffix('').name}"

            # Border from music.
            source = f"{scene} Music Border"
            await film.create_input(
                source,
                "ffmpeg_source",
                scene=scene,
                local_file=f"{prefix}-half.{suffix}",
                lock=True,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            intro_sources.append(source)

            source = f"{scene} Music Logo"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=scene,
                local_file=f"{prefix}-logo-circle-"
                f"{DEFAULT_FOREGROUND}.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=scene,
                positionX=BORDER_PX,
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)

            # Music itself.
            source = f"{scene} Music"
            await film.create_input(
                source,
                "ffmpeg_source",
                scene=scene,
                local_file=f"{asset_prefix}{music.name}",
                lock=True,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[1],
                volume=app.config_param("music_volume", None),
            )
            intro_sources.append(source)

        # Health bar.
        source = f"{scene} Health Bar"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_HEALER}.avi",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        main_sources.append(source)
        await film.set_transform(
            item_id,
            scene=scene,
            lock=True,
            positionX=X_OFFSET,
            positionY=BORDER_PX + app.config_param("healthbar_y_offset", 0),
            **CROP_KWARGS[
                app.config_param("layout_width", DEFAULT_LAYOUT_WIDTH)
            ],
        )
        await film.create_source_filter(
            "Opacity",
            "color_filter_v2",
            source=source,
            opacity=OPACITY,
        )

        intro_frames, outro_frames = await generate_intro_outro(app)

        # Intro movie.
        intro_source = "Intro Animation"
        await film.create_input(
            intro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}intro-8x9-circle.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
            lock=True,
        )

        # Outro movie.
        outro_source = "Outro Animation"
        await film.create_input(
            outro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}outro-8x9-circle.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
            lock=True,
        )

        fps = app.config_param("fps", 0, strict=True)

        # Pause and reset everything.
        await film.pause_and_cursor(
            fps, *main_sources, *intro_sources, outro_source, intro_source
        )

        # Load timings.
        action_frames = intro_frames + round(await action_time_s(app) * fps)

        # Reduce action time and increase startup time until movie is within
        # limit.
        extra_startup_frames = 0
        while action_frames + outro_frames > (MAX_SHORT_S - 1) * fps:
            extra_startup_frames += 1
            action_frames -= 1

        actions = [
            sleep_frames(fps)[1],
            # Play main sources (tied to game).
            *(build_media_input_action(PLAY, name=x)[1] for x in main_sources),
            # Start intro sources (music assets and intro movie).
            *list(fsleep(round(app.config_param("startup_s", 0) * fps))),
            *(
                build_media_input_action(PLAY, name=x)[1]
                for x in intro_sources
            ),
        ]

        builder = ObsActionBuilder(fps)
        await handle_inner_transitions(
            app,
            builder,
            film,
            asset_prefix,
            suffix,
            0,
            is_short=True,
            short_scene=scene,
        )

        builder.sleep(extra_startup_frames)

        builder.source_action(intro_source)

        with builder.recording():
            # Wait for full intro and main body.
            builder.sleep(action_frames)

            # Play outro last.
            builder.source_action(outro_source)
            builder.sleep(outro_frames)

        actions.extend(builder.build())

        await film.conn.batch(*actions, sleep_frames(fps)[1])

    return 0


async def dps_short(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""

    async with obs_film(app, kind=VideoType.HALF_SHORT) as (
        film,
        asset_prefix,
    ):
        scene = "DPS Short"
        await film.add_scene(scene, switch=True)

        main_sources = []
        intro_sources: list[str] = []

        suffix = app.config_param("animation_suffix", "", strict=True)

        # Main video.
        source = f"{scene} Main"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_DPS}.avi",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1],
            volume=game_volume(app),
        )
        await film.set_transform(
            item_id, scene=scene, lock=True, cropLeft=480, cropRight=480
        )
        main_sources.append(source)

        # Border from game audio.
        source = f"{scene} Game Border"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_DPS}_yellow-half.{suffix}",
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        main_sources.append(source)

        source = f"{scene} Audio Logo"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_DPS}"
            f"_circle-yellow.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        main_sources.append(source)
        await film.set_transform(
            item_id,
            scene=scene,
            lock=True,
            positionX=(1920 // 2) - (256 + BORDER_PX),
            positionY=BORDER_PX,
        )

        music = app_videos_path(app).joinpath(app.config_param("music", ""))
        if music and music.is_file():
            prefix = f"{asset_prefix}{music.with_suffix('').name}"

            # Border from music.
            source = f"{scene} Music Border"
            await film.create_input(
                source,
                "ffmpeg_source",
                scene=scene,
                local_file=f"{prefix}-half.{suffix}",
                lock=True,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            intro_sources.append(source)

            source = f"{scene} Music Logo"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=scene,
                local_file=f"{prefix}-logo-circle-"
                f"{DEFAULT_BACKGROUND}.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=scene,
                positionX=BORDER_PX,
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)

            # Music itself.
            source = f"{scene} Music"
            await film.create_input(
                source,
                "ffmpeg_source",
                scene=scene,
                local_file=f"{asset_prefix}{music.name}",
                lock=True,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[1],
                volume=app.config_param("music_volume", None),
            )
            intro_sources.append(source)

        # Health bar.
        source = f"{scene} Health Bar"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_DPS}.avi",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        main_sources.append(source)
        await film.set_transform(
            item_id,
            scene=scene,
            lock=True,
            positionX=X_OFFSET,
            positionY=BORDER_PX + app.config_param("healthbar_y_offset", 0),
            **CROP_KWARGS[
                app.config_param("layout_width", DEFAULT_LAYOUT_WIDTH)
            ],
        )
        await film.create_source_filter(
            "Opacity",
            "color_filter_v2",
            source=source,
            opacity=OPACITY,
        )

        intro_frames, outro_frames = await generate_intro_outro(app)

        # Intro movie.
        intro_source = "Intro Animation"
        await film.create_input(
            intro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}intro-8x9-circle-yellow.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
            lock=True,
        )

        # Outro movie.
        outro_source = "Outro Animation"
        await film.create_input(
            outro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}outro-8x9-circle-yellow.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
            lock=True,
        )

        fps = app.config_param("fps", 0, strict=True)

        # Pause and reset everything.
        await film.pause_and_cursor(
            fps, *main_sources, *intro_sources, outro_source, intro_source
        )

        # Load timings.
        action_frames = intro_frames + round(await action_time_s(app) * fps)

        # Reduce action time and increase startup time until movie is within
        # limit.
        extra_startup_frames = 0
        while action_frames + outro_frames > (MAX_SHORT_S - 1) * fps:
            extra_startup_frames += 1
            action_frames -= 1

        actions = [
            sleep_frames(fps)[1],
            # Play main sources (tied to game).
            *(build_media_input_action(PLAY, name=x)[1] for x in main_sources),
            # Start intro sources (music assets and intro movie).
            *list(fsleep(round(app.config_param("startup_s", 0) * fps))),
            *(
                build_media_input_action(PLAY, name=x)[1]
                for x in intro_sources
            ),
        ]

        builder = ObsActionBuilder(fps)
        await handle_inner_transitions(
            app,
            builder,
            film,
            asset_prefix,
            suffix,
            0,
            is_short=True,
            short_scene=scene,
        )

        builder.sleep(extra_startup_frames)

        builder.source_action(intro_source)

        with builder.recording():
            # Wait for full intro and main body.
            builder.sleep(action_frames)

            # Play outro last.
            builder.source_action(outro_source)
            builder.sleep(outro_frames)

        actions.extend(builder.build())

        await film.conn.batch(*actions, sleep_frames(fps)[1])

    return 0
