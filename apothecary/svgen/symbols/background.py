"""
A module implementing background image generation routines.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.color.resolve import get_color
from svgen.element import Element
from svgen.element.rect import Rect


def gradient_background(
    viewbox: ViewBox, config: dict[str, Any]
) -> tuple[list[Element], list[Element]]:
    """Create a border with a gradient."""

    ident = "background-gradient"

    background = Rect(viewbox.box)
    background["fill"] = f"url('#{ident}')"

    # last step is handling for pan
    gradient = Element(
        tag="radialGradient",
        id=ident,
        r=config.get("r", "50%"),
        fx=config.get("fx", "50%"),
        fy=config.get("fy", "50%"),
    )

    start_color = str(
        get_color(
            config["start_color"],
            lightness=config.get("lightness_sign", 1)
            * config.get("lightness_bias", 0),
            delta=True,
        )
    )

    gradient.children.append(
        Element(tag="stop", offset="0%", attrib={"stop-color": start_color})
    )
    gradient.children.append(
        Element(
            tag="stop",
            offset="100%",
            attrib={"stop-color": config["stop_color"]},
        )
    )

    return [gradient], [background]
