"""
Create a logo made of outlines only.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.color.resolve import get_color
from svgen.element import Element
from svgen.shapes.chip import add_outline_chip

# internal
from apothecary.svgen.symbols import DEFAULT, get_symbol_adder


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    logo_box = viewbox.box.to_square(scale=0.97)

    color = config["color"]

    # Create the base chip.
    result, body = add_outline_chip(
        logo_box, pin_color=color, circle_color=color
    )
    body["fill"] = "none"
    body["stroke"] = get_color(color)  # type: ignore
    body["stroke-width"] = 3.0

    result.extend(get_symbol_adder(DEFAULT)(body.rect, {"color": color}))

    # from svgen.element.rect import Rect
    # from svgen.shapes.chip import handle_debug
    # result.extend(handle_debug(Rect.centered(viewbox), count=12))

    return result
