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
from apothecary.audio.sample import FrameDataGenerator, logo_graphic
from apothecary.svgen.config import SvgenConfig
from apothecary.video import DEFAULT_FPS


def flag_animation_data(initial: float, delta: float) -> dict[str, Any]:
    """Get animation data for the logo flag."""

    return {
        "opacity": initial + delta,
        "scale": 0.9 * (initial + delta),
        "color_kwargs": {"saturation": delta},
    }


def intro_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del fps
    del width
    del height

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        del time_s
        return flag_animation_data(1, -percent)

    return frame_data


def outro_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del fps
    del width
    del height

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        del time_s
        return flag_animation_data(0, percent)

    return frame_data


async def generate(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project="guild")
    fps = app.config_param("fps", DEFAULT_FPS)
    num_frames = int(fps * app.config_param("duration_s", 4))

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
            for variant in ["16x9-circle", "16x9-circle-yellow"]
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
            for variant in ["16x9-circle", "16x9-circle-yellow"]
        )
    )

    return 0
