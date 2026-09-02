"""
A module implementing gnomish-army-knife related runtimepy tasks.
"""

# built-in
import asyncio

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.obs.context import app_videos_path
from apothecary.svgen.animations import (
    intro_frame_data_meta,
    outro_frame_data_meta,
    time_percent,
)
from apothecary.svgen.config import SvgenConfig
from apothecary.video.measure import count_frames


async def generate_intro_outro(app: AppInfo) -> tuple[int, int]:
    """A developmental application."""

    fps = app.config_param("fps", 0, strict=True)

    intro_project = app.config_param("intro_project", "", strict=True)
    intro_duration = app.config_param("intro_duration_s", 2)

    canvas_width = app.config_param("canvas_width", 0, strict=True)
    canvas_height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    base = app_videos_path(app)

    # Always generate both variants so just verify they're the correct ones.
    variants = [
        ("16x9-circle", canvas_width, canvas_height),
        ("16x9-circle-yellow", canvas_width, canvas_height),
    ]
    if app.config_param("do_vertical", True):
        variants.append(("8x9-circle", canvas_width // 2, canvas_height))
        variants.append(
            ("8x9-circle-yellow", canvas_width // 2, canvas_height)
        )

    intro_tasks = []
    outro_tasks = []
    for variant, width, height in variants:
        output = base.joinpath(f"intro-{variant}.{suffix}")
        intro_tasks.append(
            logo_graphic(
                output,
                SvgenConfig(project=intro_project),
                variant,
                fps,
                width,
                height,
                frame_data=intro_frame_data_meta,
                raw=time_percent(
                    fps,
                    intro_duration,
                    intro_linger_s=app.config_param("intro_linger_s", None),
                ),
                dry_run=output.is_file(),
            )
        )

        output = base.joinpath(f"outro-{variant}.{suffix}")
        outro_tasks.append(
            logo_graphic(
                output,
                SvgenConfig(
                    project=app.config_param("outro_project", intro_project)
                ),
                variant,
                fps,
                width,
                height,
                frame_data=outro_frame_data_meta,
                raw=time_percent(
                    fps,
                    app.config_param("outro_duration_s", intro_duration),
                    outro_linger_s=app.config_param("outro_linger_s", None),
                ),
                dry_run=output.is_file(),
            )
        )

    return (await asyncio.gather(*intro_tasks))[0], (
        await asyncio.gather(*outro_tasks)
    )[0]


async def action_time_s(app: AppInfo) -> float:
    """Get the action-time parameter for WoW videos."""

    # Allow explicit configuration.
    time_s = app.config_param("action_time_s", 0.0)
    if time_s:
        return time_s

    frames = app.config_param("source_frames", 0)
    if not frames:
        clips: list[tuple[int, int]] = app.config_param("clips", [])
        if clips:
            frames = sum(end - start for start, end in clips)
        else:
            frames = await count_frames(
                app_videos_path(app).joinpath("dps1.avi"), logger=app.logger
            )

    fps = app.config_param("fps", 0, strict=True)

    intro_frames, outro_frames = await generate_intro_outro(app)

    app.logger.info("Source total frames: %d.", frames)
    app.logger.info(
        "Intro frames: %d (%f seconds).", intro_frames, intro_frames / fps
    )
    app.logger.info(
        "Outro frames: %d (%f seconds).", outro_frames, outro_frames / fps
    )

    frames -= intro_frames + outro_frames
    time_s = frames / fps
    app.logger.info("Action frames: %d (%f seconds).", frames, time_s)

    return time_s


async def compute_action_time(app: AppInfo) -> int:
    """
    An application for computing the 'action_time_s' configuration parameter.
    """

    await action_time_s(app)

    return 0
