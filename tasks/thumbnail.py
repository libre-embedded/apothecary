"""
A module implementing interfaces for generating video thumbnails.
"""

# built-in
import asyncio
from shutil import rmtree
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


DEFAULT_TEXT_COLOR = "lime"


async def thumbnail_base(  # pylint: disable=too-many-locals
    app: AppInfo,
    *variant_strs: str,
    project: str = "guild",
    color: str = DEFAULT_TEXT_COLOR,
    clean: bool = False,
    idx_offset: int = 0,
) -> None:
    """Record a YouTube short with OBS."""

    config = SvgenConfig(project=project)

    # SVG canvas will still be 1080p coordinates.
    if any("1x1" in variant for variant in variant_strs):
        width = 3000
        height = width
    elif any("9x16" in variant for variant in variant_strs):
        width, height = VideoType.FULL_SHORT.width_height(app)
    else:
        width, height = VideoType.FOURK.width_height(app)

    base = app_videos_path(app)

    font_size = (height // 12) * app.config_param("font_scalar", 1)

    data: dict[str, Any] = {}
    texts: list[dict[str, Any]] = app.config_param("thumbnail_texts", [])
    if texts:
        data["text"] = texts
    else:
        data["text"] = [
            {
                "y": font_size * 5 / 4,
                "size": f"{font_size}px",
                "color": color,
                "opacity": app.config_param("thumbnail_text_opacity", 0.5),
            }
        ]
        project_thumbnail_data(app, data, font_size, width)

    subdir = base.joinpath("thumbnail")

    if clean:
        rmtree(subdir, ignore_errors=True)

    subdir.mkdir(parents=True, exist_ok=True)

    variants = await asyncio.gather(
        *(
            config.png(
                cosmic_logo_config,
                variant_str,
                width=width,
                height=height,
                data=data,
            )
            for variant_str in variant_strs
        )
    )
    for idx, variant in enumerate(variants):
        assert variant is not None
        with subdir.joinpath(f"variant{idx + idx_offset}.png").open(
            "wb"
        ) as path_fd:
            path_fd.write(variant)


async def music_thumbnails(app: AppInfo) -> int:
    """Create YouTube video thumbnails."""

    variants = [
        app.config_param(
            "intro_variant",
            app.config_param("music_thumbnail_variant", "16x9-wh"),
        ),
        app.config_param(
            "outro_variant",
            app.config_param("music_thumbnail_variant1", "16x9-bl"),
        ),
    ]
    variants.append(variants[0].replace("16x9", "9x16"))
    variants.append(variants[1].replace("16x9", "9x16"))

    colors = [
        app.config_param("album_text_color", DEFAULT_TEXT_COLOR),
        app.config_param("album_text_color1", DEFAULT_TEXT_COLOR),
    ]
    colors.append(colors[0])
    colors.append(colors[1])

    for idx, variant in enumerate(variants):
        await thumbnail_base(
            app,
            variant,
            color=colors[idx],
            idx_offset=idx,
        )

    return 0


async def mix_thumbnail(app: AppInfo) -> int:
    """Create YouTube video thumbnails."""
    await thumbnail_base(
        app,
        app.config_param("mix_thumbnail_variant", "16x9-wh"),
        color=app.config_param("album_text_color", DEFAULT_TEXT_COLOR),
    )
    return 0


async def album_thumbnail(app: AppInfo) -> int:
    """Create YouTube video thumbnails."""

    await thumbnail_base(
        app,
        app.config_param("album_thumbnail_variant", "1x1-wh"),
        color=app.config_param("album_text_color", DEFAULT_TEXT_COLOR),
    )

    return 0


async def cod_thumbnail(app: AppInfo) -> int:
    """Create YouTube video thumbnails."""
    await thumbnail_base(app, "16x9-wh")
    return 0


async def wow_thumbnail(app: AppInfo) -> int:
    """Create YouTube video thumbnails."""
    await thumbnail_base(
        app, app.config_param("intro_variant", "", strict=True)
    )
    return 0
