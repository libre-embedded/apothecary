"""
A module implementing interfaces for multi-video mixes.
"""

# built-in
import asyncio
from typing import cast

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.asyncio.cli import run_command
from vcorelib.dict.cache import FileCache

# internal
from apothecary.obs import ObsActions, build_media_input_action, fsleep
from apothecary.obs.animations import AnimationManager
from apothecary.obs.context import (
    app_common_path,
    app_videos_path,
    app_windows_common,
    obs_film,
    recording_scope,
)
from apothecary.obs.film import RESTART
from apothecary.obs.settings import VideoType
from apothecary.video.measure import count_frames


async def make_transitions(app: AppInfo) -> int:
    """An application for producing OBS films."""

    scene = "transitions"
    kind = VideoType.FOURK

    suffix = app.config_param("animation_suffix", "", strict=True)

    async with obs_film(app, kind=VideoType.FOURK, recordings_name=scene) as (
        film,
        prefix,
    ):
        await film.add_scene(scene, switch=True)

        animations = AnimationManager(
            app.config_param("fps", 0, strict=True),
            film,
            prefix,
            app_common_path(app),
            app_windows_common(app),
            scene,
        )

        sources: dict[str, dict[str, str]] = {"intro": {}, "outro": {}}

        for variant in ["wh", "circle", "circle-yellow"]:
            for subdir in ["intro", "outro"]:
                sources[subdir][variant] = animations.stage_source(
                    subdir, f"{kind.aspect_str}-{variant}-2-4k.{suffix}"
                )

        await animations.add_staged_sources()

        for variant in ["circle", "circle-yellow"]:
            with animations.builder.recording():
                animations.builder.source_action(
                    sources["intro"]["wh"], action=RESTART
                )
                animations.builder.sleep(30 + 9)
                animations.builder.source_action(
                    sources["outro"][variant], action=RESTART
                )
                animations.builder.sleep(133)

            animations.builder.sleep(60)

            with animations.builder.recording():
                animations.builder.source_action(
                    sources["intro"][variant], action=RESTART
                )
                animations.builder.sleep(30 + 9)
                animations.builder.source_action(
                    sources["outro"]["wh"], action=RESTART
                )
                animations.builder.sleep(133)

            animations.builder.sleep(60)

        await film.conn.batch(*animations.builder.build())

    return 0


async def handle_4k_upscales(app: AppInfo) -> int:
    """Handle just-in-time 4k upscaling."""

    videos = app.config_param("videos", [""], strict=True)
    base_path = app_videos_path(app)
    video_suffix = app.config_param("source_video_suffix", "", strict=True)
    width = app.config_param("canvas_width", 0, strict=True) * 2
    height = app.config_param("canvas_height", 0, strict=True) * 2

    # Handle 4k upscale.
    for video in videos:
        path = base_path.joinpath(f"{video}.{video_suffix}")
        if not path.is_file():
            raw_path = base_path.joinpath(f"{video}_1080p.{video_suffix}")
            assert raw_path.is_file(), video

            await run_command(
                app.logger,
                "ffmpeg",
                "-i",
                str(raw_path),
                "-vf",
                f"scale={width}x{height}",
                "-lossless",
                "1",
                "-c:v",
                "utvideo",
                "-c:a",
                "copy",
                str(path),
            )

    return 0


async def prod(app: AppInfo) -> int:
    """An application for producing OBS films."""

    assert await handle_4k_upscales(app) == 0

    async with obs_film(app, kind=VideoType.FOURK) as (film, prefix):
        videos = app.config_param("videos", [""], strict=True)
        base_path = app_videos_path(app)

        # Load file paths.
        paths = {}
        for item in base_path.iterdir():
            if item.is_file():
                paths[item.with_suffix("").name] = (item, prefix + item.name)

        # Load duration data.
        with FileCache(
            base_path.joinpath("durations.yaml")
        ).loaded() as durations:
            tasks = {}
            for video in videos:
                if video not in durations:
                    tasks[video] = asyncio.create_task(
                        count_frames(paths[video][0])
                    )
            if tasks:
                await asyncio.gather(*tasks.values())
                for video, task in tasks.items():
                    durations[video] = task.result()

            # Set up scene.
            scene = "mix"
            await film.add_scene(scene, switch=True)
            paths_added = set()
            for path in reversed(videos):
                if path not in paths_added:
                    await film.create_input(
                        path,
                        "ffmpeg_source",
                        scene=scene,
                        local_file=paths[path][1],
                        restart_on_activate=False,
                        stop=True,
                        hw_decode=True,
                        tracks=[1],
                        lock=True,
                    )
                    paths_added.add(path)

            actions: ObsActions = []
            with recording_scope(actions):
                for video in videos:
                    actions.append(
                        build_media_input_action(RESTART, name=video)[1]
                    )
                    actions.extend(list(fsleep(cast(int, durations[video]))))
            await film.conn.batch(*actions)

    return 0
