"""
A module implementing intro video generating interfaces.
"""

# built-in
import asyncio
import math
from pathlib import Path
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio.sample import FrameDataGenerator, logo_graphic
from apothecary.svgen.config import SvgenConfig
from apothecary.video import DEFAULT_FPS


def flag_animation_data(
    initial: float,
    delta: float,
    time_s: float,
    frequency: float = 2 / 3,
    angle_range: int = 60,
    initial_scale: float = 0.9,
) -> dict[str, Any]:
    """Get animation data for the logo flag."""

    scale = initial_scale * (initial + delta)

    trig = math.sin(frequency * math.tau * time_s)

    return {
        "offset": angle_range * trig,
        "opacity": initial + delta,
        "gradient_magnitude": (initial + delta) / 2,
        "scale": scale,
        "color_kwargs": {"saturation": delta},
        "translation": {"dx": scale * 240 * trig},
    }


def intro_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""
        return flag_animation_data(1, -percent, time_s)

    return frame_data


def outro_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""
        return flag_animation_data(0, percent, time_s)

    return frame_data


async def generate(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project="guild")
    fps = app.config_param("fps", DEFAULT_FPS)
    num_frames = int(fps * app.config_param("duration_s", 6))

    param1 = []
    param2 = []
    for idx in range(num_frames):
        # time (seconds)
        param1.append(idx / fps)

        # percent
        param2.append(idx / num_frames)

    base = Path("build")
    # img_dir = base.joinpath("images")
    # rmtree(img_dir)
    # img_dir.mkdir()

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
                raw=(param1, param2),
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
                raw=(param1, param2),
            )
            for variant in variants
        )
    )

    return 0
