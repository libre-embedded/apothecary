"""
A module implementing intro video generating interfaces.
"""

# built-in
import asyncio
from pathlib import Path
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.svgen.animations import (
    FrameDataGenerator,
    intro_frame_data_meta,
    outro_frame_data_meta,
    time_percent,
)
from apothecary.svgen.animations.text import compose_text
from apothecary.svgen.config import SvgenConfig


def app_videos_path(app: AppInfo) -> Path:
    """Get path to videos."""

    return Path(app.config_param("asset_unix", "", strict=True)).joinpath(
        app.config_param("videos_subdir", "")
    )


def overlay_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        if time_s == 0:
            return {}

        size = 32
        x_pos = (width // 2) + (size // 2)
        y_pos = height // 3

        texts = []
        for item in [
            str(round(time_s * fps)),
            f"{time_s:.3f}s",
            f"{100*percent:.3f}%",
        ]:
            texts.append(
                {
                    "text": item,
                    "x": x_pos,
                    "y": y_pos,
                    "color": "lime",
                    "size": size,
                }
            )
            y_pos += size

        return {"text": texts, "opacity": 0.6}

    return frame_data


async def generate_overlay(app: AppInfo) -> int:
    """A developmental application."""

    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)
    fps = app.config_param("fps", 0, strict=True)

    base = app_videos_path(app)

    await logo_graphic(
        base.joinpath(f"overlay.{suffix}"),
        SvgenConfig(project="text"),
        "frame_info_overlay",
        fps,
        width,
        height,
        compose=compose_text,
        frame_data=overlay_frame_data_meta,
        raw=time_percent(
            fps, app.config_param("overlay_duration_s", 0, strict=True)
        ),
    )

    return 0


async def generate_intro_outro(app: AppInfo) -> tuple[int, int]:
    """A developmental application."""

    fps = app.config_param("fps", 0, strict=True)

    intro_project = app.config_param("intro_project", "", strict=True)
    intro_variant = app.config_param("intro_variant", "", strict=True)
    intro_duration = app.config_param("intro_duration_s", 0, strict=True)

    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    base = app_videos_path(app)

    return await asyncio.gather(
        logo_graphic(
            base.joinpath(f"intro.{suffix}"),
            SvgenConfig(project=intro_project),
            intro_variant,
            fps,
            width,
            height,
            frame_data=intro_frame_data_meta,
            raw=time_percent(
                fps,
                intro_duration,
                intro_linger_s=app.config_param("intro_linger_s", None),
            ),
        ),
        logo_graphic(
            base.joinpath(f"outro.{suffix}"),
            SvgenConfig(
                project=app.config_param("outro_project", intro_project)
            ),
            app.config_param("outro_variant", intro_variant),
            fps,
            width,
            height,
            frame_data=outro_frame_data_meta,
            raw=time_percent(
                fps,
                app.config_param("outro_duration_s", intro_duration),
                outro_linger_s=app.config_param("outro_linger_s", None),
            ),
        ),
    )


async def generate(app: AppInfo) -> int:
    """A developmental application."""

    fps = app.config_param("fps", 0, strict=True)
    intro_frames, outro_frames = await generate_intro_outro(app)
    app.logger.info(
        "Intro frames: %d (%ss), outro frames: %d (%ss)",
        intro_frames,
        intro_frames / fps,
        outro_frames,
        outro_frames / fps,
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

    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)

    variants = ["16x9-circle", "16x9-circle-yellow"]
    suffix = app.config_param("animation_suffix", "", strict=True)

    # intros
    await asyncio.gather(
        *(
            logo_graphic(
                base.joinpath("svgen", f"intro-{variant}.{suffix}"),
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
                base.joinpath("svgen", f"outro-{variant}.{suffix}"),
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
