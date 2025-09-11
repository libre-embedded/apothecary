"""
Create guild border graphics.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.color.resolve import get_color
from svgen.element import Element
from svgen.element.path import PathBuilder, PathCmd


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    builder = PathBuilder()
    builder.point(viewbox.box.top_left, PathCmd.MOVE)

    builder.horizontal(viewbox.width)
    builder.vertical(viewbox.height)
    builder.horizontal(-viewbox.width)
    builder.close()

    return [
        builder.path(
            attrib={
                "fill": "none",
                "stroke-width": config["stroke_width"],
                "stroke": get_color(config["color"]),
            }
        )
    ]
