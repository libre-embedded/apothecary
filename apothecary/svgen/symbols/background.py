"""
A module implementing background image generation routines.
"""

# built-in
from collections.abc import Iterator
from typing import Any

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.color.gradient import lightness_gradient
from svgen.color.resolve import get_color
from svgen.element import Element
from svgen.element.rect import Rect


def gradient_background(
    viewbox: ViewBox, config: dict[str, Any]
) -> tuple[list[Element], list[Element]]:
    """Create a border with a gradient."""

    ident = "background-gradient"

    background = Rect(viewbox.box)
    background["fill"] = f"url('#{ident}')"

    # last step is handling for pan
    gradient = Element(
        tag="radialGradient",
        id=ident,
        r=config.get("r", "50%"),
        fx=config.get("fx", "50%"),
        fy=config.get("fy", "50%"),
    )

    start_color = str(
        get_color(
            config["start_color"],
            lightness=config.get("lightness_sign", 1)
            * config.get("lightness_bias", 0),
            delta=True,
        )
    )

    gradient.children.append(
        Element(tag="stop", offset="0%", attrib={"stop-color": start_color})
    )
    gradient.children.append(
        Element(
            tag="stop",
            offset="100%",
            attrib={"stop-color": config["stop_color"]},
        )
    )

    return [gradient], [background]


def gradient_background_monochrome(
    viewbox: ViewBox, config: dict[str, Any]
) -> tuple[list[Element], list[Element]]:
    """Create a border with a gradient."""

    ident = "background-gradient-monochrome"

    background = Rect(viewbox.box)
    background["fill"] = f"url('#{ident}')"

    magnitude = config.get("gradient_magnitude", 0) * config.get(
        "gradient_scalar", 1
    )
    color = config.get("color", "logo.purple")
    color_kwargs = config.get("color_kwargs", {})

    gradient = lightness_gradient(
        (
            "0%",
            str(
                get_color(
                    color, lightness=magnitude, delta=True, **color_kwargs
                )
            ),
        ),
        ("50%", str(get_color(color, **color_kwargs, delta=True))),
        (
            "100%",
            str(
                get_color(
                    color, lightness=-magnitude, delta=True, **color_kwargs
                )
            ),
        ),
        id=ident,
        r=config.get("r", "50%"),
        fx=config.get("fx", "50%"),
        fy=config.get("fy", "50%"),
    )

    return [gradient], [background]


def animated_background_monochrome_config(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create logo elements."""

    defs, children = gradient_background_monochrome(viewbox, config)
    yield Element(tag="defs", children=defs)
    yield from children


def animated_background_config(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create logo elements."""

    defs, children = gradient_background(viewbox, config)
    yield Element(tag="defs", children=defs)
    yield from children
