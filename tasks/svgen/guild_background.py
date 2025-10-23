"""
Create guild background graphics.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element

# internal
from apothecary.svgen.symbols.background import gradient_background


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    defs, children = gradient_background(viewbox, config)
    return [Element(tag="defs", children=defs)] + children
