"""
A module implementing SVG development interfaces.
"""

# built-in
from pathlib import Path

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command

# internal
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    svg, cfg = SvgenConfig(project="guild").svg(
        "circle",
        data={
            # "background": {"color": "black"},
            "gradient_magnitude": 1 / 2,
            "scale": 0.75,
            "opacity": 0.5,
            # nothing can render the shadows yet
            # "circle": {"shadow": {"stdDeviation": 3}},
        },
        # data={"circle": {"color": "logo.purple"}, "color": "logo.yellow"},
    )
    svg.children.extend(cosmic_logo_config(svg.viewbox, cfg))

    out_dir = Path("build", "svgen")
    path = out_dir.joinpath("test.svg")

    with path.open("w", encoding=DEFAULT_ENCODING) as path_fd:
        svg.encode(path_fd)

    await run_command(
        app.logger,
        "convert",
        "-background",
        "none",
        "-density",
        "1024x1024",
        str(path),
        str(out_dir.joinpath("test.png")),
    )

    return 0
