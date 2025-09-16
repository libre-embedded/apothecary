"""
A module implementing SVG development interfaces.
"""

# built-in
from pathlib import Path

# third-party
from runtimepy.net.arbiter.info import AppInfo
from svgen.element import Element
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command

# internal
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.border import gradient_border


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    svg, cfg = SvgenConfig(project="guild_borders").svg(
        "dev",
        data={
            "opacity": 0.5,
            "stroke_width": 50,
            "magnitude": 0.25,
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
