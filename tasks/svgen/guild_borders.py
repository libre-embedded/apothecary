"""
Create guild border graphics.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    # borders handled by svgen
    del config

    from svgen.element.circle import Circle

    circle = Circle.centered(viewbox.box, radius_scale=0.5, color="blue")
    circle.style.add({"filter": "drop-shadow(0px 10px 20px);"})

    return [circle]
