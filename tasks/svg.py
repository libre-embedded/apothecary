"""
A module implementing SVG development interfaces.
"""

# built-in
from pathlib import Path

# third-party
from runtimepy.net.arbiter.info import AppInfo
from svgen.color.resolve import get_color
from svgen.element import Element
from svgen.element.path import PathBuilder, PathCmd
from svgen.element.rect import Rect
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command

# internal
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import lightness_gradient


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    svg, cfg = SvgenConfig(project="guild_borders").svg("dev", data={})
    del cfg

    color = "logo.purple"
    magnitude = 0.2

    color_minus = str(get_color(color, lightness=-magnitude, delta=True))
    color_plus = str(get_color(color, lightness=magnitude, delta=True))
    color_center = str(get_color(color))

    defs = [
        Element(
            tag="defs",
            children=[
                lightness_gradient(
                    ("0%", color_minus),
                    ("50%", color_center),
                    ("100%", color_plus),
                    id="border-gradient",
                    tag="linearGradient",
                )
            ],
        )
    ]
    svg.children = defs

    stroke_width = 50

    builder = PathBuilder()

    # horizontals
    # need left/right gradiant, similar to logo circle radial gradient

    # top
    base = Rect.centered(
        svg.viewbox, height_scale=stroke_width / svg.viewbox.height
    )
    base["fill"] = "url('#border-gradient')"
    # translations for top and bottom
    svg.children.append(base)

    # verticals
    # just compute the +/- magnitude for gradient value (default 0) and use
    # those two colors for left and right

    # left
    builder.cmds = []
    builder.point(svg.viewbox.box.bottom_left, PathCmd.MOVE)
    builder.vertical(-svg.viewbox.height)
    svg.children.append(
        builder.path(
            attrib={
                "stroke-width": stroke_width,
                "stroke": color_minus,
            }
        )
    )
    # right
    builder.cmds = []
    builder.point(svg.viewbox.box.top_right, PathCmd.MOVE)
    builder.vertical(svg.viewbox.height)
    svg.children.append(
        builder.path(
            attrib={
                "stroke-width": stroke_width,
                "stroke": color_plus,
            }
        )
    )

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
