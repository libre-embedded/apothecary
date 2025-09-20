"""
A module implementing SVG development interfaces.
"""

# built-in
from pathlib import Path
from typing import Any, Iterator

# third-party
from runtimepy.net.arbiter.info import AppInfo
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.svgen.animations import FrameDataGenerator
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.border import gradient_border


def animated_border_config(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create logo elements."""

    defs, children = gradient_border(viewbox, config)
    yield Element(tag="defs", children=defs)
    yield from children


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
            "opacity": ((volume - 0.5) / 2) + 0.5,
            "gradient_magnitude": balance / 2,
        }

    return frame_data


async def border_video(app: AppInfo) -> int:
    """A developmental application."""

    out_dir = Path("build", "svgen")
    path = out_dir.joinpath("border.webm")

    await logo_graphic(
        path,
        SvgenConfig(project="guild_animated_borders"),
        app.config_param("variant", "purple"),
        60,
        1920,
        1080,
        compose=animated_border_config,
        frame_data=border_frame_data_meta,
        filter_depth=3,
        add_audio=True,
    )

    return 0


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    svg, cfg = SvgenConfig(project="guild_borders").svg(
        "dev",
        data={
            "opacity": 0.5,
            "stroke_width": 50,
            "gradient_magnitude": 0.25,
            "color": "logo.purple",
        },
    )

    defs, children = gradient_border(svg.viewbox, cfg)
    svg.children = [Element(tag="defs", children=defs)] + children

    out_dir = Path("build", "svgen")
    path = out_dir.joinpath("test.svg")

    with path.open("w", encoding=DEFAULT_ENCODING) as path_fd:
        svg.encode(path_fd)

    await run_command(
        app.logger,
        # was crashing on border images
        # "convert",
        # "-background",
        # "none",
        # "-density",
        # "1920x1080",
        "inkscape",
        "-w",
        "1920",
        "-h",
        "1080",
        str(path),
        "-o",
        str(out_dir.joinpath("test.png")),
    )

    return 0
