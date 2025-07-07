"""
Create the guild logo graphic.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.color.resolve import get_color
from svgen.element import Element
from svgen.element.circle import Circle

# internal
from apothecary.svgen.symbols.cosmic import cosmic_logo


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    result: list[Element] = []

    circle = Circle.centered(viewbox.box)

    scale = 1.0

    print(config)

    if "circle" in config:
        circle.style.add_color(
            config["circle"].get("color", "logo.yellow"), "fill"
        )
        result.append(circle)
        scale = 0.8

    # config driven
    result.append(
        cosmic_logo(
            circle,
            scale=scale,
            attrib={"fill": get_color(config.get("color", "logo.purple"))},
        )
    )

    return result
