"""
A module implementing interfaces for recording YouTube shorts.
"""

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.io import ARBITER

# internal
from apothecary.audio import stereo_chunks
from apothecary.gak.obs import (
    BORDER_PX,
    CROP_KWARGS,
    DEFAULT_DPS,
    DEFAULT_HEALER,
    OPACITY,
    X_OFFSET,
)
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
from apothecary.obs.film import PLAY
from apothecary.obs.settings import VideoType
from apothecary.obs.time import ObsActionBuilder

MAX_SHORT_S = 180

# pylint: disable=too-many-statements, too-many-locals


async def instrumental_base(app: AppInfo, kind: VideoType) -> int:
    """Record a YouTube short with OBS."""

    async with obs_film(app, kind=kind) as (film, asset_prefix):
        canvas_width, canvas_height = kind.width_height(app)
        is_portrait = canvas_height > canvas_width

        scene = f"Instrumental {'Short' if is_portrait else 'Video'}"
        await film.add_scene(scene, switch=True)

        sources = []

        has_vocals = app.config_param("has_vocals", True)
        suffix = app.config_param("animation_suffix", "", strict=True)
        color = "black" if has_vocals else "white"
        background_color = "white" if has_vocals else "black"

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
        source = "Intro Animation"
        intro_outro_name = (
            f"{'9x16' if is_portrait else '16x9'}-{color[:2]}-2.{suffix}"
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
        await film.pause_and_cursor(fps, *sources, outro_source)

        actions: ObsActions = []
        with recording_scope(actions):
            actions.extend(
                [build_media_input_action(PLAY, name=x)[1] for x in sources]
            )

            # Sleep (for as long as the first track is).
            with WaveReader.from_path(
                app_videos_path(app).joinpath(track)
            ) as reader:
                num_frames = len(list(stereo_chunks(reader, fps)))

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
            local_file=f"{asset_prefix}background-black"
            f"{'-vertical' if is_portrait else ''}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )
        sources.append(source)

        corner_length = 512
        center_length = max(canvas_height, canvas_width) - (2 * corner_length)
        color = "white"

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
        intro_outro_name = (
            f"{'9x16' if is_portrait else '16x9'}-{color[:2]}-2.{suffix}"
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

            # Sleep (for as long as the first track is).
            with WaveReader.from_path(
                app_videos_path(app).joinpath(track)
            ) as reader:
                num_frames = len(list(stereo_chunks(reader, fps)))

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
            volume=app.config_param("game_volume", None),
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

        music = app_videos_path(app).joinpath(
            app.config_param("music", "", strict=True)
        )
        assert music.is_file(), music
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

        source = f"{scene} Music Logo"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{prefix}-logo-circle-white.{suffix}",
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
            item_id, scene=scene, lock=True, positionX=X_OFFSET, **CROP_KWARGS
        )
        await film.create_source_filter(
            "Opacity",
            "color_filter_v2",
            source=source,
            opacity=OPACITY,
        )

        # Intro movie.
        intro_source = "Intro Animation"
        _, item_id = await film.create_input(
            intro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}intro-8x9-circle.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id, scene=scene, lock=True, cropLeft=480, cropRight=480
        )

        # Outro movie.
        outro_source = "Outro Animation"
        _, item_id = await film.create_input(
            outro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}outro-8x9-circle.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id, scene=scene, lock=True, cropLeft=480, cropRight=480
        )

        fps = app.config_param("fps", 0, strict=True)

        # Pause and reset everything.
        await film.pause_and_cursor(
            fps, *main_sources, *intro_sources, outro_source, intro_source
        )

        # Load timings.
        startup_frames = round(
            app.config_param("startup_s", 0, strict=True) * fps
        )
        action_frames = app.config_param(
            "intro_frames", 0, strict=True
        ) + round(app.config_param("action_time_s", 0, strict=True) * fps)
        outro_frames = app.config_param("outro_frames", 0, strict=True)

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
            *list(fsleep(startup_frames)),
            *(
                build_media_input_action(PLAY, name=x)[1]
                for x in intro_sources
            ),
        ]

        actions.extend(list(fsleep(extra_startup_frames)))
        actions.append(build_media_input_action(PLAY, name=intro_source)[1])

        with recording_scope(actions):
            # Wait for full intro and main body.
            actions.extend(list(fsleep(action_frames)))

            # Play outro last.
            actions.append(
                build_media_input_action(PLAY, name=outro_source)[1]
            )
            actions.extend(list(fsleep(outro_frames)))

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
            volume=app.config_param("game_volume", None),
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

        music = app_videos_path(app).joinpath(
            app.config_param("music", "", strict=True)
        )
        assert music.is_file(), music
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

        source = f"{scene} Audio Logo"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}{DEFAULT_DPS}_circle-yellow.{suffix}",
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

        source = f"{scene} Music Logo"
        _, item_id = await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{prefix}-logo-circle-black.{suffix}",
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
            item_id, scene=scene, lock=True, positionX=X_OFFSET, **CROP_KWARGS
        )
        await film.create_source_filter(
            "Opacity",
            "color_filter_v2",
            source=source,
            opacity=OPACITY,
        )

        # Intro movie.
        intro_source = "Intro Animation"
        _, item_id = await film.create_input(
            intro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}intro-8x9-circle-yellow.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id, scene=scene, lock=True, cropLeft=480, cropRight=480
        )

        # Outro movie.
        outro_source = "Outro Animation"
        _, item_id = await film.create_input(
            outro_source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}outro-8x9-circle-yellow.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
        )
        await film.set_transform(
            item_id, scene=scene, lock=True, cropLeft=480, cropRight=480
        )

        fps = app.config_param("fps", 0, strict=True)

        # Pause and reset everything.
        await film.pause_and_cursor(
            fps, *main_sources, *intro_sources, outro_source, intro_source
        )

        # Load timings.
        startup_frames = round(
            app.config_param("startup_s", 0, strict=True) * fps
        )
        action_frames = app.config_param(
            "intro_frames", 0, strict=True
        ) + round(app.config_param("action_time_s", 0, strict=True) * fps)
        outro_frames = app.config_param("outro_frames", 0, strict=True)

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
            *list(fsleep(startup_frames)),
            *(
                build_media_input_action(PLAY, name=x)[1]
                for x in intro_sources
            ),
        ]

        actions.extend(list(fsleep(extra_startup_frames)))
        actions.append(build_media_input_action(PLAY, name=intro_source)[1])

        with recording_scope(actions):
            # Wait for full intro and main body.
            actions.extend(list(fsleep(action_frames)))

            # Play outro last.
            actions.append(
                build_media_input_action(PLAY, name=outro_source)[1]
            )
            actions.extend(list(fsleep(outro_frames)))

        await film.conn.batch(*actions, sleep_frames(fps)[1])

    return 0
