"""
A module implementing borders with gradients.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.color.resolve import get_color
from svgen.element import Element
from svgen.element.path import PathBuilder, PathCmd
from svgen.element.rect import Rect

# internal
from apothecary.svgen.symbols.cosmic import lightness_gradient


def gradient_border(
    viewbox: ViewBox, config: dict[str, Any]
) -> tuple[list[Element], list[Element]]:
    """Create a border with a gradient."""

    color = config.get("color", "logo.purple")
    magnitude = config.get("gradient_magnitude", 0)
    stroke_width = config.get("stroke_width", 4)

    color_minus = str(get_color(color, lightness=-magnitude, delta=True))
    color_plus = str(get_color(color, lightness=magnitude, delta=True))
    color_center = str(get_color(color))

    # Only need one gradient used by top and bottom.
    defs = [
        lightness_gradient(
            ("0%", color_minus),
            ("50%", color_center),
            ("100%", color_plus),
            id="border-gradient",
            tag="linearGradient",
        )
    ]
    children: list[Element] = []

    # horizontals

    # top
    base = Rect.centered(
        viewbox,
        height_scale=stroke_width / viewbox.height,
        translation={"dy": -viewbox.height / 2},
    )
    base["fill"] = "url('#border-gradient')"
    children.append(base)

    # bottom
    base = Rect.centered(
        viewbox,
        height_scale=stroke_width / viewbox.height,
        translation={"dy": viewbox.height / 2},
    )
    base["fill"] = "url('#border-gradient')"
    children.append(base)

    # verticals

    builder = PathBuilder()

    # left
    builder.cmds = []
    builder.point(viewbox.box.bottom_left, PathCmd.MOVE)
    builder.vertical(-viewbox.height)
    children.append(
        builder.path(
            attrib={"stroke-width": stroke_width, "stroke": color_minus}
        )
    )
    # right
    builder.cmds = []
    builder.point(viewbox.box.top_right, PathCmd.MOVE)
    builder.vertical(viewbox.height)
    children.append(
        builder.path(
            attrib={"stroke-width": stroke_width, "stroke": color_plus}
        )
    )

    return defs, children
