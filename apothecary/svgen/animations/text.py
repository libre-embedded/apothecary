"""
A module implementing text composing interfaces.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute import attributes
from svgen.attribute.viewbox import ViewBox
from svgen.cartesian.point import Point
from svgen.element import Element


class Text(Element):
    """A text element."""


def compose_text(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    # everything manually positioned
    del viewbox

    result: list[Element] = []

    for text in config.get("text", []):
        loc = Point(x=text.get("x", 0.0), y=text.get("y", 0.0))
        elem = Text(
            text=text["text"],
            attrib=[loc.x_attr, loc.y_attr]
            + attributes({"font-size": text.get("size", "1em")}),
        )

        elem.style.add({"font-family": text.get("family", "CascadiaCode")})

        elem.style.add_color(
            text.get("color", "logo.purple"), **text.get("color_kwargs", {})
        )

        result.append(elem)

    return result
