"""
A module implementing automation for recording sub-clips from raw recordings.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.math import nano_str
from vcorelib.math.constants import to_nanos

# internal
from apothecary.obs.clips import ObsClips
from apothecary.obs.context import app_videos_path, obs_film
from apothecary.obs.settings import VideoType
from apothecary.obs.time import ObsActionBuilder


async def combiner(app: AppInfo) -> int:
    """Combine clips."""

    del app

    return 0


async def count(app: AppInfo) -> int:
    """Count configured clip duration."""

    duration = 0.0
    for segment in app.config_param("clips", [[0, 0]], strict=True):
        duration += segment[1] - segment[0]
    # convert to seconds
    duration /= app.config_param("fps", 1, strict=True)

    app.logger.info(
        "Total clip time: %ss.", nano_str(to_nanos(duration), True)
    )

    return 0


async def cutter(app: AppInfo) -> int:
    """Cut clips."""

    main = None
    for item in app_videos_path(app).iterdir():
        if item.name.endswith(".avi"):
            main = item
            break
    assert main is not None

    async with obs_film(app, kind=VideoType.STANDARD) as (film, prefix):
        scene = "clips"
        await film.add_scene(scene, switch=True)

        # Add main clip.
        source = "main"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=prefix + main.name,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1],
            lock=True,
        )

        fps = app.config_param("fps", 0, strict=True)
        await film.pause_and_cursor(fps, source)

        builder = ObsActionBuilder(fps)
        builder.source_action(source)
        for segment in app.config_param("clips", [[0, 0]], strict=True):
            builder.record_actions[segment[0]] = True
            builder.record_actions[segment[1]] = False

        await film.conn.batch(*builder.build())

    return 0


async def viewer(app: AppInfo) -> int:
    """View clips."""

    # Wait for stop button press.
    clips = list(app.search_structs(ObsClips))[0]
    await clips.async_init_env()  # libre-embedded/runtimepy/pull/340
    await clips.exit.wait()

    return 0
