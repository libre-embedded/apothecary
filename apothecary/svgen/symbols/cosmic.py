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
from svgen.element.svg import Svg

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

    circle = Circle.centered(
        viewbox.box, radius_scale=config.get("scale", 1.0)
    )
    if "translation" in config:
        circle = circle.translate(Translation(**config["translation"]))

    scale = 1.0

    circle_cfg = config.get("circle", {})
    if circle_cfg.get("color"):
        circle.style.add_color(circle_cfg["color"], "fill")
        yield circle
        scale *= circle_cfg.get("scale", 0.8)
        if "style" in circle_cfg:
            circle.style.add(circle_cfg["style"])

    data = {"fill": get_color(config.get("color", "logo.purple"))}

    yield cosmic_logo(
        circle, scale=scale, attrib=data, offset=config.get("offset", 0)
    )


def cosmic_logo_config2(svg: Svg, config: dict[str, Any]) -> Iterator[Element]:
    """Create logo elements."""

    yield from cosmic_logo_config(svg.viewbox, config)
