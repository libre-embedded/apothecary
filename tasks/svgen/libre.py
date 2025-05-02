"""
todo
"""

# built-in
from typing import Any

# third-party
from svgen.attribute import attributes
from svgen.attribute.viewbox import ViewBox
from svgen.cartesian.point import Point
from svgen.element import Element
from svgen.shapes.chip import add_chip

# internal
from apothecary.svgen.symbols import DEFAULT, get_symbol_adder


class Text(Element):
    """A text element."""


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    logo_box = viewbox.box.to_square(scale=0.667).translate(-55)

    # Create the base chip.
    result, body = add_chip(
        logo_box,
        body_color="scss.dark",
        pin_color="scss.gray-700",
        circle_color="scss.gray-600",
    )

    result.extend(
        get_symbol_adder(DEFAULT)(body.rect, {"color": "scss.gray-300"})
    )

    del body

    # Add text elements.
    for text in config.get("text", []):
        loc = Point(x=text.get("x", 0.0), y=text.get("y", 0.0))
        elem = Text(
            text=text["text"],
            attrib=[loc.x_attr, loc.y_attr]
            + attributes({"font-size": text.get("size", "1em")}),
        )

        elem.style.add({"font-family": text.get("family", "CascadiaCode")})

        elem.style.add_color(text.get("color", "scss.gray-300"))

        result.append(elem)

    return result
