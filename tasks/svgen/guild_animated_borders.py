"""
Create guild border graphics."""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element

# internal
from apothecary.audio.border import animated_border_config


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    return list(animated_border_config(viewbox, config))
