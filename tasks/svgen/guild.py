"""
Create the guild logo graphic.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element

# internal
from apothecary.svgen.symbols.cosmic import cosmic_logo_config


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    return list(cosmic_logo_config(viewbox.box, config))
