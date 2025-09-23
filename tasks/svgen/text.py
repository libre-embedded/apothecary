"""
A module implementing text-rendering SVG utilities.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element

# internal
from apothecary.svgen.animations.text import compose_text


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""
    return compose_text(viewbox, config)
