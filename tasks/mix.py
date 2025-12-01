"""
A module implementing interfaces for multi-video mixes.
"""

# built-in
import asyncio

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio import stereo_chunks
from apothecary.audio.path import audio_extracted
from apothecary.obs import ObsActions, build_media_input_action, fsleep
from apothecary.obs.context import app_videos_path, obs_film, recording_scope
from apothecary.obs.film import PLAY
from apothecary.obs.settings import VideoType


async def prod(app: AppInfo) -> int:
    """An application for producing OBS films."""

    async with obs_film(app, kind=VideoType.FOURK) as (film, prefix):
        # Load file paths.
        paths = {}
        for item in app_videos_path(app).iterdir():
            if item.is_file():
                paths[item.with_suffix("").name] = (item, prefix + item.name)

        # Load duration data.
        fps = app.config_param("fps", 0, strict=True)
        durations = app.config_param("durations", {})
        videos = app.config_param("videos", [""], strict=True)
        for video in videos:
            if video not in durations:
                async with audio_extracted(
                    app.logger, paths[video][0]
                ) as audio:
                    with WaveReader.from_path(audio) as reader:
                        durations[video] = len(
                            list(stereo_chunks(reader, fps))
                        )

        # Set up scene.
        scene = "mix"
        await film.add_scene(scene, switch=True)
        for path in reversed(videos):
            await film.create_input(
                path,
                "ffmpeg_source",
                scene=scene,
                local_file=paths[path][1],
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[1],
                lock=True,
            )
        await asyncio.sleep(0.5)
        await film.pause_and_cursor(fps, *videos)
        await asyncio.sleep(0.5)

        actions: ObsActions = []
        with recording_scope(actions):
            for video in videos:
                actions.append(build_media_input_action(PLAY, name=video)[1])
                actions.extend(list(fsleep(durations[video])))
        await film.conn.batch(*actions)

    app.logger.info(durations)

    return 0
