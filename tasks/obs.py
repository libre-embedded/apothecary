# pylint: disable=too-many-lines

"""
A module implementing OBS-related tasks.

https://github.com/obsproject/obs-websocket/
blob/master/docs/generated/protocol.md#enums
"""

# built-in
import asyncio
from collections.abc import Iterator
from contextlib import AsyncExitStack, suppress
from typing import Any, NamedTuple

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.io import ARBITER

# internal
from apothecary.audio import stereo_chunks
from apothecary.audio.config import game_volume
from apothecary.gak.obs import (
    BORDER_PX,
    setup_dps_healer,
    setup_dps_scene,
    setup_healer_dps,
    setup_healer_scene,
)
from apothecary.gak.tasks import action_time_s, generate_intro_outro
from apothecary.obs import (
    MAX_SLEEP_FRAMES,
    ObsActions,
    ObsWebsocketConnection,
    build_media_input_action,
    set_scene,
    sleep_frames,
)
from apothecary.obs.context import app_videos_path, obs_film, recording_scope
from apothecary.obs.film import PLAY, RESTART, AudioMonitorType, ObsFilm
from apothecary.obs.settings import VideoType
from apothecary.obs.time import ObsActionBuilder

SCENES = {
    "Healer Full": setup_healer_scene,
    "DPS Full": setup_dps_scene,
    "H/D": setup_healer_dps,
    "D/H": setup_dps_healer,
}


async def info(app: AppInfo) -> int:
    """Get OBS instance information."""

    async with obs_film(app) as (film, _):
        app.logger.info(film.input_kind_settings["ffmpeg_source"])
        app.logger.info("------------------------------------------------")
        app.logger.info(film.source_filter_settings["color_filter_v2"])
        app.logger.info("------------------------------------------------")

    return 0


async def add_music_logo_sources(
    film: ObsFilm,
    app: AppInfo,
    music: str,
    asset_prefix: str,
    suffix: str,
    music_volume: float | None = None,
) -> tuple[list[str], list[str]]:
    """Add sources for animated music logos."""

    intro_sources = []
    music_sources = []

    path = app_videos_path(app).joinpath(music)
    base = path.with_suffix("")
    # note: below assumes all animations are generated
    assert path.is_file(), path
    for name in SCENES:
        prefix = f"{asset_prefix}{base.name}"

        # might not be necessary
        # await film.switch_to_scene(name)

        # Add music logos.
        source = f"{name} Music Logo"
        if name == "Healer Full":
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-circle-white.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=BORDER_PX,
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
        elif name == "DPS Full":
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-circle-black.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=BORDER_PX,
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
        elif name == "H/D":
            source = f"{name} Music Logo Left"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-left-circle-white.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=(1920 // 2) - (256 + BORDER_PX),
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
            source = f"{name} Music Logo Right"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-right-circle-black.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=(1920 // 2 + BORDER_PX),
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
        elif name == "D/H":
            source = f"{name} Music Logo Left"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-left-circle-black.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=(1920 // 2) - (256 + BORDER_PX),
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
            source = f"{name} Music Logo Right"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-right-circle-white.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=(1920 // 2 + BORDER_PX),
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)

        source = f"{name} Music"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=name,
            local_file=f"{asset_prefix}{path.name}",
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1, 2],
            volume=music_volume,
            monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
        )
        music_sources.append(source)

        # Add border webm if found.
        border = path.with_suffix(f".{suffix}")
        if border.is_file():
            source = f"{name} Outer Border"
            await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{asset_prefix}{border.name}",
                lock=True,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            intro_sources.append(source)
        else:
            app.logger.info(
                "File '%s' not found, not adding animated borders.",
                border,
            )

    return intro_sources, music_sources


class WowFilmInfo(NamedTuple):
    """Parameters required to produce WoW films."""

    intro_frames: int
    outro_scene: str
    outro_source: str
    outro_frames: int
    action_time_s: float
    do_intro: bool = True
    do_transitions: bool = True
    do_outro: bool = True

    def actions(self, builder: ObsActionBuilder, actions: ObsActions) -> None:
        """Build an action list."""

        # Still need to sleep for timing, but do it outside of recording scope.
        if not self.do_intro:
            actions.append(sleep_frames(self.intro_frames)[1])

        # Needed for outro timing (only use-case for this).
        if not self.do_transitions and self.do_outro:
            assert not self.do_intro
            actions.extend(builder.build(pad_to_s=self.action_time_s))

        with recording_scope(actions):
            # Intro animation.
            if self.do_intro:
                actions.append(sleep_frames(self.intro_frames)[1])

            # Transitions.
            if self.do_transitions:
                actions.extend(builder.build(pad_to_s=self.action_time_s))

            # Outro animation.
            if self.do_outro:
                actions.extend(
                    [
                        set_scene(self.outro_scene)[1],
                        build_media_input_action(PLAY, name=self.outro_source)[
                            1
                        ],
                        sleep_frames(self.outro_frames)[1],
                    ]
                )


async def record_manual(app: AppInfo) -> int:
    """A routine for recording songs."""

    async with obs_film(app, kind=VideoType.STANDARD) as (film, _):

        fps = app.config_param("fps", 0, strict=True)
        base = app_videos_path(app)

        tracks = [
            "vocal mix",
            "white center",
            "white drums left",
            "white drums right",
            "white keys",
            "white bass",
            "black background",
        ]

        await film.pause_and_cursor(fps, *tracks)

        actions: ObsActions = []
        with recording_scope(actions):
            # Un-pause everything.
            actions.extend(
                [build_media_input_action(PLAY, name=x)[1] for x in tracks]
            )

            # Sleep (for as long as the first track is).
            with WaveReader.from_path(
                base.joinpath("vocal_mix.wav")
            ) as reader:
                actions.extend(
                    ObsActionBuilder(fps).build(
                        pad_to_s=len(list(stereo_chunks(reader, fps))) / fps
                    )
                )

        await film.conn.batch(*actions)
        film.conn.log_stats()

    return 0


async def setup_song(app: AppInfo) -> int:
    """A routine for recording songs."""

    async with obs_film(
        app,
        kind=VideoType.MINI,
        record_audio=app.config_param("record_audio", True),
    ) as (
        _,
        __,
    ):
        pass

    return 0


async def record_song(app: AppInfo) -> int:
    """A routine for recording songs."""

    async with obs_film(
        app,
        kind=VideoType.MINI,
        record_audio=app.config_param("record_audio", True),
    ) as (
        film,
        asset_prefix,
    ):

        fps = app.config_param("fps", 0, strict=True)

        # Reset tracks.
        base = app_videos_path(app)
        suffix = "wav"
        tracks: list[str] = [
            x
            for x in app.config_param("tracks", [""], strict=True)
            if base.joinpath(f"{x}.{suffix}").is_file()
        ]
        assert tracks
        app.logger.info("Found files for tracks: %s.", tracks)

        # Load (initial) track volume data.
        volumes: dict[str, float] = app.config_param("volume", {})
        mix = app.config_param("mix", "")
        if mix:
            volumes.update(app.config_param("mixes", {mix: {}})[mix])

        syncs: dict[str, int] = app.config_param("sync", {})

        scene_name = "record_song"
        await film.add_scene(scene_name, switch=True)

        # add the sources
        for track in tracks:
            await film.create_input(
                track,
                "ffmpeg_source",
                scene=scene_name,
                local_file=f"{asset_prefix}{track}.wav",
                lock=True,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[1],
                volume=volumes.get(track, 1.0),
                sync_offset_ms=syncs.get(track),
                monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
            )

        await film.pause_and_cursor(fps, *tracks)

        actions: ObsActions = []
        with recording_scope(
            actions, do_record=app.config_param("record_video", True)
        ):
            # Un-pause everything.
            actions.extend(
                [build_media_input_action(PLAY, name=x)[1] for x in tracks]
            )

            # Sleep (for as long as the first track is).
            with WaveReader.from_path(
                base.joinpath(f"{tracks[0]}.{suffix}")
            ) as reader:
                actions.extend(
                    ObsActionBuilder(fps).build(
                        pad_to_s=len(list(stereo_chunks(reader, fps))) / fps
                    )
                )

        await film.conn.batch(*actions)
        film.conn.log_stats()

    return 0


async def quad(app: AppInfo) -> int:
    """An application for producing OBS films."""

    async with obs_film(app, kind=VideoType.FOURK) as (film, _):

        fps = app.config_param("fps", 0, strict=True)

        # Reset tracks.
        tracks: list[str] = app.config_param("tracks", [], strict=True)
        await film.pause_and_cursor(fps, *tracks)

        actions: ObsActions = []
        with recording_scope(actions):
            # Un-pause everything.
            actions.extend(
                [build_media_input_action(PLAY, name=x)[1] for x in tracks]
            )

            # Sleep (for as long as the first track is).
            with WaveReader.from_path(
                app_videos_path(app).joinpath(f"{tracks[0]}.wav")
            ) as reader:
                actions.extend(
                    ObsActionBuilder(fps).build(
                        pad_to_s=len(list(stereo_chunks(reader, fps)))
                    )
                )

        await film.conn.batch(*actions)
        film.conn.log_stats()

    return 0


async def intro_outro(
    app: AppInfo,
) -> int:
    """Generate intro and outro movies."""

    await generate_intro_outro(app)
    return 0


# pylint: disable=too-many-locals,too-many-statements,too-many-branches
async def build_quad(app: AppInfo) -> int:
    """Build multi-view movie for transition workflow."""

    scenes = ["Healer Full", "H/D", "DPS Full", "D/H"]

    # Create quadrant movies.
    for scene in scenes:
        assert await prod_base(app, [scene], True, False, True, False) == 0
        await asyncio.sleep(2.0)

    recordings_dir = app_videos_path(app).joinpath("recordings")

    async with obs_film(app, kind=VideoType.FOURK) as (film, asset_prefix):
        scene = "build_quad"
        await film.add_scene(scene, switch=True)

        # Get latest 4 recordings.
        recordings = sorted(recordings_dir.iterdir())[-4:]

        text_kwargs = {
            "color": 4278255360,
            "opacity": 80,
            "mute": True,
            "tracks": [],
            "font": {
                "face": "Cascadia Code",
                "flags": 0,
                "size": 48,
                "style": "Regular",
            },
            "scene": scene,
        }
        text_x = 16 + 512 + 64
        text_y = 16

        # Add sources.
        idx = 0
        await film.create_input(
            scenes[idx],
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}recordings\\{recordings[idx].name}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            lock=True,
            tracks=[],
            mute=True,
        )
        _, item_id = await film.create_input(
            f"{scenes[idx]} text",
            "text_gdiplus_v3",
            text=scenes[idx],
            **text_kwargs,  # type: ignore
        )
        await film.set_transform(
            item_id, scene=scene, positionX=text_x, positionY=text_y, lock=True
        )
        idx = 1
        _, item_id = await film.create_input(
            scenes[idx],
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}recordings\\{recordings[idx].name}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1],  # use this audio
        )
        await film.set_transform(
            item_id, scene=scene, positionX=0, positionY=1080, lock=True
        )
        _, item_id = await film.create_input(
            f"{scenes[idx]} text",
            "text_gdiplus_v3",
            text=scenes[idx],
            **text_kwargs,  # type: ignore
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionX=text_x,
            positionY=text_y + 1080,
            lock=True,
        )
        idx = 2
        _, item_id = await film.create_input(
            scenes[idx],
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}recordings\\{recordings[idx].name}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        await film.set_transform(
            item_id, scene=scene, positionX=1920, positionY=1080, lock=True
        )
        _, item_id = await film.create_input(
            f"{scenes[idx]} text",
            "text_gdiplus_v3",
            text=scenes[idx],
            **text_kwargs,  # type: ignore
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionX=text_x + 1920,
            positionY=text_y + 1080,
            lock=True,
        )
        idx = 3
        _, item_id = await film.create_input(
            scenes[idx],
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}recordings\\{recordings[idx].name}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[],
            mute=True,
        )
        await film.set_transform(
            item_id, scene=scene, positionX=1920, positionY=0, lock=True
        )
        _, item_id = await film.create_input(
            f"{scenes[idx]} text",
            "text_gdiplus_v3",
            text=scenes[idx],
            **text_kwargs,  # type: ignore
        )
        await film.set_transform(
            item_id,
            scene=scene,
            positionX=text_x + 1920,
            positionY=text_y,
            lock=True,
        )

        # Pause and reset everything.
        fps = app.config_param("fps", 0, strict=True)
        await film.pause_and_cursor(fps, *scenes)

        actions: ObsActions = []
        with recording_scope(actions):
            # Un-pause everything.
            actions.extend(
                [build_media_input_action(PLAY, name=x)[1] for x in scenes]
            )

            # Sleep for action duration.
            sleep_count = round(await action_time_s(app) * fps)
            while sleep_count > 0:
                iteration = min(sleep_count, MAX_SLEEP_FRAMES)
                actions.append(sleep_frames(iteration)[1])
                sleep_count -= iteration

        await film.conn.batch(*actions)
        film.conn.log_stats()

        # Remove intermediates.
        # for path in recordings:
        #     path.unlink()
        # await asyncio.sleep(0.1)
        # Move quad view file to base directory.
        # final = list(sorted(recordings_dir.iterdir()))[-1]
        # final.rename(final.joinpath("..", f"quad_view{final.suffix}"))

    return 0


def wow_inner_transition_points(
    offset: int, animation_duration: int, clips: list[tuple[int, int]]
) -> Iterator[int]:
    """Get the frame indices that inner transitions need to be centered on."""

    frame_index = 0

    # Cut needs to be hidden by the only fully opaque frame.
    animation_offset = (animation_duration // 2) + 1

    for start, end in clips[:-1]:
        delta = end - start

        full = min(animation_offset, delta)
        frame_index += delta - full

        result = frame_index - offset
        assert result >= 0
        yield result

        frame_index += full


async def handle_inner_transitions(
    app: AppInfo,
    builder: ObsActionBuilder,
    film: ObsFilm,
    asset_prefix: str,
    suffix: str,
    intro_frames: int,
    is_short: bool = False,
    short_scene: str | None = None,
) -> None:
    """Add inner-transition sources and schedule transition restarts."""

    clips: list[tuple[int, int]] = app.config_param("clips", [])

    if not clips:
        return

    async def add_transitions(scene: str, variant: str) -> None:
        """Add transitions based on scene and variant."""

        source = f"{scene} Inner Transition"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{asset_prefix}..\\common\\"
            f"inner\\{variant}-0p5.{suffix}",
            lock=True,
            restart_on_activate=False,
            hw_decode=True,
            mute=True,
            stop=True,
            tracks=[],
        )

        for frame in wow_inner_transition_points(intro_frames, 61, clips):
            app.logger.info("inner: %d", frame)
            builder.source_actions.setdefault(frame, [])
            builder.source_actions[frame].append((source, RESTART))

    if is_short:
        assert short_scene
        await add_transitions(
            short_scene,
            "8x9-circle" if "Healer" in short_scene else "8x9-circle-yellow",
        )
    else:
        for scene in SCENES:
            if "Full" in scene:
                # Determine animation variant.
                variant = ""
                if scene == app.config_param("intro_scene", "", strict=True):
                    variant = app.config_param(
                        "intro_variant", "", strict=True
                    )
                elif scene == app.config_param("outro_scene", "", strict=True):
                    variant = app.config_param(
                        "outro_variant", "", strict=True
                    )
                assert variant

                await add_transitions(scene, variant)


async def prod_base(
    app: AppInfo,
    linear_actions: list[str | float | int],
    overlay: bool,
    do_intro: bool,
    do_transitions: bool,
    do_outro: bool,
    **kwargs,
) -> int:
    """Base interface for production recording tasks."""

    intro_frames, outro_frames = await generate_intro_outro(app)

    fps = app.config_param("fps", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    app.logger.info(
        "Using intro frames: %d (%.1fs), outro frames: %d (%.1fs).",
        intro_frames,
        intro_frames / fps,
        outro_frames,
        outro_frames / fps,
    )

    async with obs_film(app, kind=VideoType.STANDARD, **kwargs) as (
        film,
        asset_prefix,
    ):
        # Set up scenes and sources.
        sources = []
        scene_setup_kwargs: dict[str, dict[str, Any]] = app.config_param(
            "scene_setup_kwargs", {}
        )
        volume = game_volume(app)
        for name, method in SCENES.items():
            sources.extend(
                await method(  # type: ignore
                    film,
                    name,
                    asset_prefix,
                    game_volume=volume,
                    **scene_setup_kwargs.get(name, {}),
                )
            )

        # Select initial scene.
        intro_scene = app.config_param("intro_scene", "", strict=True)
        outro_scene = app.config_param("outro_scene", "", strict=True)
        music_offset: int = round(
            app.config_param("music_offset_s", 0.0) * fps
        )

        intro_sources = []
        music_sources = []

        # Handle music sources.
        music = app.config_param("music", "")
        if music:
            result = await add_music_logo_sources(
                film,
                app,
                music,
                asset_prefix,
                suffix,
                music_volume=app.config_param("music_volume", None),
            )
            intro_sources.extend(result[0])

            if music_offset != 0:
                music_sources.extend(result[1])
            else:
                intro_sources.extend(result[1])

        source = "Intro Animation"
        intro_variant = app.config_param("intro_variant", "", strict=True)
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=intro_scene,
            local_file=f"{asset_prefix}intro-{intro_variant}.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )
        intro_sources.append(source)

        outro_source = "Outro Animation"
        await film.create_input(
            outro_source,
            "ffmpeg_source",
            scene=outro_scene,
            local_file=(
                f"{asset_prefix}outro-"
                f"{app.config_param('outro_variant', intro_variant)}.{suffix}"
            ),
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )

        # Add overlay.
        builder = ObsActionBuilder(fps)
        overlay_sources = []
        if overlay:
            for name, method in SCENES.items():
                source = f"{name} Overlay"
                await film.create_input(
                    source,
                    "ffmpeg_source",
                    scene=name,
                    local_file=f"{asset_prefix}..\\common\\overlay.{suffix}",
                    restart_on_activate=False,
                    pause=True,
                    hw_decode=True,
                    lock=True,
                    tracks=[],
                )
                overlay_sources.append(source)
                builder.source_action(source)

        # Pause and set cursor only when all sources are added.
        await film.pause_and_cursor(
            fps,
            *sources,
            *intro_sources,
            *music_sources,
            outro_source,
            *overlay_sources,
        )

        # Load all linear actions.
        builder.linear(*linear_actions)
        builder.transitions.update(app.config_param("frame_actions", {}))

        await handle_inner_transitions(
            app, builder, film, asset_prefix, suffix, intro_frames
        )

        # Handle positive music offset via action builder.
        if music_offset > 0:
            builder.source_action(*music_sources, frame_index=music_offset)

        inter = round(app.config_param("inter_s", 0, strict=True) * fps)

        # Set starting scene.
        pre_record = [
            # disable preview (???)
            sleep_frames(inter)[1],
            set_scene(intro_scene)[1],
            sleep_frames(inter)[1],
        ]

        # Handle negative music offset via early start and delay.
        if music_offset < 0:
            pre_record += [
                *(
                    build_media_input_action(PLAY, name=x)[1]
                    for x in music_sources
                ),
                sleep_frames(abs(music_offset))[1],
            ]

        # Start main sources.
        pre_record += [
            *(build_media_input_action(PLAY, name=x)[1] for x in sources),
        ]

        # Play intro sources after possible startup delay.
        startup_s = round(app.config_param("startup_s", 0) * fps)
        if startup_s:
            pre_record.append(sleep_frames(startup_s)[1])
        pre_record += [
            *(build_media_input_action(PLAY, name=x)[1] for x in intro_sources)
        ]

        # Open source projectors.
        index: int
        for index, source in app.config_param("source_projectors", {}).items():
            await film.conn.obs_request(
                "OpenSourceProjector",
                data={"sourceName": source, "monitorIndex": int(index)},
            )

        all_actions = [*pre_record]

        if app.config_param("init_only", False):
            app.logger.info(
                "Detected 'init_only' - running pre-record sequence."
            )
            await film.conn.batch(*all_actions)

            app.logger.info("Waiting for cancel.")
            while not app.stop.is_set() and not film.conn.disabled:
                await asyncio.gather(film.conn.poll(), asyncio.sleep(0.1))
        else:
            WowFilmInfo(
                intro_frames,
                outro_scene,
                outro_source,
                outro_frames,
                await action_time_s(app),
                do_intro=do_intro,
                do_transitions=do_transitions,
                do_outro=do_outro,
            ).actions(builder, all_actions)
            await film.conn.batch(*all_actions, sleep_frames(inter)[1])
            film.conn.log_stats()

    app.logger.info(
        "(reminder) Used intro frames: %d (%.1fs), outro frames: %d (%.1fs).",
        intro_frames,
        intro_frames / fps,
        outro_frames,
        outro_frames / fps,
    )

    return 0


async def prod(app: AppInfo) -> int:
    """An application for producing OBS films."""

    return await prod_base(
        app,
        app.config_param("actions", []),
        False,  # should never use overlay here
        app.config_param("do_intro", True),
        app.config_param("do_transitions", True),
        app.config_param("do_outro", True),
        record_audio=app.config_param("record_audio", False),
    )


async def setup_scenes(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    async with obs_film(app) as (film, asset_prefix):
        # Set up scenes and sources.
        sources = []
        scene_setup_kwargs: dict[str, dict[str, Any]] = app.config_param(
            "scene_setup_kwargs", {}
        )
        for name, method in SCENES.items():
            sources.extend(
                await method(  # type: ignore
                    film,
                    name,
                    asset_prefix,
                    **scene_setup_kwargs.get(name, {}),
                )
            )

        await asyncio.sleep(6)
        await film.pause_and_cursor(60, *sources)
        await asyncio.sleep(6)
        await film.conn.batch(
            *(build_media_input_action(PLAY, name=x)[1] for x in sources)
        )

        with suppress(KeyboardInterrupt):
            await asyncio.sleep(5 * 60)

        # Set scene order and create transitions.
        # scenes = ["DPS Full", "D/H", "Healer Full", "H/D"]
        # transitions = []
        # fps = app.config_param("fps", 0, strict=True)
        # for _ in range(2):
        #     for scene in scenes:
        #         transitions.append(sleep_frames(12 * fps)[1])
        #         transitions.append(set_scene(scene)[1])
        # await film.record(sources, scenes[-1], transitions, 16 * fps, fps)

    return 0


async def obs_requests(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    conn = app.single(kind=ObsWebsocketConnection)

    async with AsyncExitStack() as stack:
        film = ObsFilm(stack, conn)
        await film.init()

        while not app.stop.is_set() and not conn.disabled:
            await conn.poll()
            await asyncio.sleep(0.1)

    return 0


async def update_protocol(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    del app

    # Decode protocol data.
    data: dict[str, Any] = ARBITER.decode(
        "../../obsproject/obs-websocket/docs/generated/protocol.json",
        require_success=True,
    ).data

    enum_data: dict[str, Any] = {}

    for enum in data["enums"]:
        mapping: dict[str, Any] = {}
        auto = 1
        for item in enum["enumIdentifiers"]:
            name = item["enumIdentifier"]
            description = item["description"]
            value = auto
            if name != item["enumValue"]:
                value = eval(  # pylint: disable=eval-used
                    str(item["enumValue"]),
                    {},
                    {key: value["value"] for key, value in mapping.items()},
                )
                description += f" ({item['enumValue']})"
            else:
                auto += 1

            mapping[name] = {"value": value, "description": description}

        enum_data[enum["enumType"]] = {"enum": mapping}

    ARBITER.encode("local/ifgen/obs.yaml", {"enums": enum_data})

    return 0
