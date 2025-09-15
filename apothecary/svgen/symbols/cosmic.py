"""
A module implementing an interface for drawing the cosmic insurgency logo.
"""

# built-in
from typing import Any, Iterator

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.cartesian.mutate import Translation
from svgen.color.resolve import get_color
from svgen.element import Element
from svgen.element.circle import Circle
from svgen.element.path import Path, PathBuilder

# internal
from apothecary.svgen import symmetrical_polar


def cosmic_logo(
    circle: Circle, scale: float = 1.0, offset: float = 0, **kwargs
) -> Path:
    """Create the cosmic insurgency logo."""

    builder = PathBuilder()

    # Main body.
    base = 40
    angle = 50
    symmetrical_polar(
        builder,
        circle,
        (base, 1),
        (base + angle, 1),
        (base + (8 / 7 * angle), 2 / 3),
        (base + (7 / 4 * angle), 1),
        (base + (2 * angle), 5 / 12),
        (180, 1),
        scale=scale,
        offset=offset,
    )

    # Eyes.
    start = (-45, 0.7)
    symmetrical_polar(
        builder,
        circle,
        start,
        (-65, 0.65),
        (-60, 0.2),
        (-45, 0.25),
        start,
        scale=scale,
        offset=offset,
    )

    return builder.path(**kwargs)


def main_circle(viewbox: ViewBox, config: dict[str, Any]) -> Circle:
    """
    Get main circle element for logo. Even if it is not filled, it is the basis
    for the shape.
    """

    circle = Circle.centered(
        viewbox.box, radius_scale=config.get("scale", 1.0)
    )
    if "translation" in config:
        circle = circle.translate(Translation(**config["translation"]))

    return circle


def cosmic_logo_config(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create logo elements."""

    magnitude = config.get("gradient_magnitude", 0)

    color = config.get("color", "logo.purple")

    gradient = Element(tag="radialGradient", id="logo-gradient")
    gradient.children.append(
        Element(
            tag="stop",
            offset="0%",
            attrib={
                "stop-color": str(
                    get_color(color, lightness=magnitude, delta=True)
                )
            },
        )
    )
    gradient.children.append(
        Element(
            tag="stop",
            offset="50%",
            attrib={"stop-color": str(get_color(color))},
        )
    )
    gradient.children.append(
        Element(
            tag="stop",
            offset="100%",
            attrib={
                "stop-color": str(
                    get_color(color, lightness=-magnitude, delta=True)
                )
            },
        )
    )
    gradients = [gradient]

    circle = main_circle(viewbox, config)

    scale = 1.0
    circle_cfg = config.get("circle", {})
    if circle_cfg.get("color"):
        circle["fill"] = "url('#circle-gradient')"
        yield circle
        scale *= circle_cfg.get("scale", 0.8)
        if "style" in circle_cfg:
            circle.style.add(circle_cfg["style"])

        gradient = Element(tag="radialGradient", id="circle-gradient")

        color = circle_cfg["color"]
        gradient.children.append(
            Element(
                tag="stop",
                offset="0%",
                attrib={
                    "stop-color": str(
                        get_color(color, lightness=magnitude, delta=True)
                    )
                },
            )
        )
        gradient.children.append(
            Element(
                tag="stop",
                offset="50%",
                attrib={"stop-color": str(get_color(color))},
            )
        )
        gradient.children.append(
            Element(
                tag="stop",
                offset="100%",
                attrib={
                    "stop-color": str(
                        get_color(color, lightness=-magnitude, delta=True)
                    )
                },
            )
        )
        gradients.append(gradient)

    yield Element(tag="defs", children=gradients)

    yield cosmic_logo(
        circle,
        scale=scale,
        offset=config.get("offset", 0),
        fill="url('#logo-gradient')",
    )
