"""
A module implementing intro video generating interfaces.
"""

# built-in
import asyncio
from pathlib import Path

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.svgen.animations import (
    intro_frame_data_meta,
    outro_frame_data_meta,
    time_percent,
)
from apothecary.svgen.config import SvgenConfig


async def generate(app: AppInfo) -> int:
    """A developmental application."""

    fps = app.config_param("fps", 0, strict=True)
    raw = time_percent(
        fps, app.config_param("intro_duration_s", 0, strict=True)
    )

    intro_project = app.config_param("intro_project", "", strict=True)
    intro_variant = app.config_param("intro_variant", "", strict=True)

    await logo_graphic(
        Path(app.config_param("asset_unix", "", strict=True)).joinpath(
            app.config_param("videos_subdir", ""),
            f"intro-{intro_variant}.webm",
        ),
        SvgenConfig(project=intro_project),
        intro_variant,
        fps,
        1920,
        1080,
        frame_data=intro_frame_data_meta,
        raw=raw,
    )

    return 0


async def generate_all(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project="guild")
    fps = app.config_param("fps", 0, strict=True)
    raw = time_percent(
        fps, app.config_param("intro_duration_s", 0, strict=True)
    )

    base = Path(app.config_param("asset_unix", "", strict=True)).joinpath(
        app.config_param("videos_subdir", "")
    )

    width = 1920
    height = 1080

    variants = ["16x9-circle", "16x9-circle-yellow"]

    # intros
    await asyncio.gather(
        *(
            logo_graphic(
                base.joinpath("svgen", f"intro-{variant}.webm"),
                config,
                variant,
                fps,
                width,
                height,
                frame_data=intro_frame_data_meta,
                raw=raw,
            )
            for variant in variants
        )
    )

    # outros
    await asyncio.gather(
        *(
            logo_graphic(
                base.joinpath("svgen", f"outro-{variant}.webm"),
                config,
                variant,
                fps,
                width,
                height,
                frame_data=outro_frame_data_meta,
                raw=raw,
            )
            for variant in variants
        )
    )

    return 0
