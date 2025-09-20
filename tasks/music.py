"""
A module implementing music-related interfaces.
"""

# built-in
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.config import SvgenConfig
from tasks.audio import get_videos_dir
from tasks.svg import animated_border_config


def border_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        return {
            "opacity": volume,
            "gradient_magnitude": balance / 2,
        }

    return frame_data


async def outer_border(app: AppInfo) -> int:
    """Generate an outer-border animation from an audio track."""

    base = get_videos_dir(app)

    # could provide an alternative config interface that extracts track N
    # from another avi file (JIT/ephemeral)
    audio = base.joinpath(app.config_param("border_audio", "", strict=True))

    await logo_graphic(
        audio.with_suffix(".webm"),
        SvgenConfig(project="guild_animated_borders"),
        "gray",
        app.config_param("fps", 0, strict=True),
        app.config_param("canvas_width", 0, strict=True),
        app.config_param("canvas_height", 0, strict=True),
        # try no filter
        # filter_depth=app.config_param(
        #     "animation_filter_depth", 0, strict=True
        # ),
        audio=audio,
        logger=app.logger,
        compose=animated_border_config,
        frame_data=border_frame_data_meta,
        # can't get any lossless codec into webm, need to keep separate
        # add_audio=True,
    )

    return 0
