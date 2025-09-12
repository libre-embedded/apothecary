"""
A module implementing an interface for drawing the cosmic insurgency logo.
"""

# built-in
from typing import Any, Iterator

# third-party
from svgen.attribute.viewbox import ViewBox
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


def cosmic_logo_config(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create logo elements."""

    # background color / rect config

    circle = Circle.centered(
        viewbox.box, radius_scale=config.get("scale", 1.0)
    )

    scale = 1.0

    circle_cfg = config.get("circle", {})
    opacity = config.get("opacity", None)
    if circle_cfg.get("color"):
        circle.style.add_color(circle_cfg["color"], "fill")
        if opacity is not None:
            circle["fill-opacity"] = opacity
        yield circle
        scale *= circle_cfg.get("scale", 0.8)

    data = {"fill": get_color(config.get("color", "logo.purple"))}
    if opacity is not None:
        data["fill-opacity"] = opacity

    yield cosmic_logo(
        circle, scale=scale, attrib=data, offset=config.get("offset", 0)
    )
