"""
A module implementing interfaces for multi-video mixes.
"""

# built-in
from typing import cast

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.dict.cache import FileCache

# internal
from apothecary.obs import ObsActions, build_media_input_action, fsleep
from apothecary.obs.context import app_videos_path, obs_film, recording_scope
from apothecary.obs.film import PLAY
from apothecary.obs.settings import VideoType
from apothecary.video.measure import count_frames


async def prod(app: AppInfo) -> int:
    """An application for producing OBS films."""

    async with obs_film(app, kind=VideoType.FOURK) as (film, prefix):
        # Load file paths.
        paths = {}
        base_path = app_videos_path(app)
        for item in base_path.iterdir():
            if item.is_file():
                paths[item.with_suffix("").name] = (item, prefix + item.name)

        # Load duration data.
        fps = app.config_param("fps", 0, strict=True)
        videos = app.config_param("videos", [""], strict=True)

        with FileCache(
            base_path.joinpath("durations.yaml")
        ).loaded() as durations:
            for video in videos:
                if video not in durations:
                    durations[video] = await count_frames(paths[video][0])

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
            await film.pause_and_cursor(fps, *videos)

            actions: ObsActions = []
            with recording_scope(actions):
                for video in videos:
                    actions.append(
                        build_media_input_action(PLAY, name=video)[1]
                    )
                    actions.extend(list(fsleep(cast(int, durations[video]))))
            await film.conn.batch(*actions)

    return 0
