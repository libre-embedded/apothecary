"""
A module implementing interfaces for generating video thumbnails.
"""

# built-in
import asyncio
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.obs.context import app_videos_path
from apothecary.obs.settings import VideoType
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config


def project_thumbnail_data(
    app: AppInfo, data: dict[str, Any], font_size: int, width: int
) -> None:
    """Handle project-specific configs."""

    text = data["text"][0]
    title = app.config_param("youtube_name", "", strict=True)
    text["text"] = title
    text["x"] = (width / 4) - (len(title) * (font_size + 5) / 4)

    text["x"] += app.config_param("x_offset", 0)
    text["y"] += app.config_param("y_offset", 0)


async def music_thumbnails(app: AppInfo) -> int:
    """Record a YouTube short with OBS."""

    config = SvgenConfig(project="guild")

    width, height = VideoType.FOURK.width_height(app)

    base = app_videos_path(app)

    font_size = (height // 12) * app.config_param("font_scalar", 1)

    data: dict[str, Any] = {
        "text": [
            {
                "y": font_size * 5 / 4,
                "size": f"{font_size}px",
                "color": "lime",
                "opacity": 0.5,
            }
        ],
    }
    project_thumbnail_data(app, data, font_size, width)

    white, black = await asyncio.gather(
        config.png(
            cosmic_logo_config,
            "16x9-wh",
            width=width,
            height=height,
            data=data,
        ),
        config.png(
            cosmic_logo_config,
            "16x9-bl",
            width=width,
            height=height,
            data=data,
        ),
    )
    assert white is not None and black is not None

    subdir = base.joinpath("thumbnail")
    subdir.mkdir(parents=True, exist_ok=True)

    with subdir.joinpath("white.png").open("wb") as path_fd:
        path_fd.write(white)
    with subdir.joinpath("black.png").open("wb") as path_fd:
        path_fd.write(black)

    return 0
