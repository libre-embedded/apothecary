"""
A module implementing music-related interfaces.
"""

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.svgen.config import SvgenConfig
from tasks.audio import get_videos_dir
from tasks.svg import animated_border_config, border_frame_data_meta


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
        filter_depth=app.config_param(
            "animation_filter_depth", 0, strict=True
        ),
        audio=audio,
        logger=app.logger,
        compose=animated_border_config,
        frame_data=border_frame_data_meta,
        # can't get any lossless codec into webm, need to keep separate
        # add_audio=True,
    )

    return 0
