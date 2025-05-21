"""
Create a logo made of outlines only.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element
from svgen.shapes.chip import add_outline_chip

# internal
from apothecary.svgen.symbols import DEFAULT, get_symbol_adder


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    del config

    logo_box = viewbox.box.to_square(scale=0.667)

    # Create the base chip.
    result, body = add_outline_chip(
        logo_box,
        body_color="scss.dark",
        pin_color="scss.gray-700",
        circle_color="scss.gray-600",
    )

    result.extend(
        get_symbol_adder(DEFAULT)(body.rect, {"color": "scss.gray-300"})
    )

    return result
