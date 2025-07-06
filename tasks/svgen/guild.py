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
from svgen.element.path import PathBuilder, PathCmd


def symmetrical_polar(
    builder: PathBuilder,
    circle: Circle,
    *angles: tuple[float, float],
    offset: float = -90,
    scale: float = 1.0,
) -> None:
    """Create symmetrical points using polar information."""

    for idx, point in enumerate(
        [
            circle.raw.center.polar(
                offset + angle,
                circle.raw.radius * radius * scale,
            )
            for angle, radius in angles
        ]
        + [
            circle.raw.center.polar(
                offset - angle,
                circle.raw.radius * radius * scale,
            )
            for angle, radius in reversed(angles)
        ]
    ):
        builder.point(point, PathCmd.MOVE if idx == 0 else PathCmd.LINE)
    builder.close()


def compose(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    result: list[Element] = []

    circle = Circle.centered(viewbox.box)

    # config driven
    print(config)
    circle.style.add_color("logo.yellow", "fill")
    result.append(circle)
    scale = 0.8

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
    )

    # config driven
    result.append(builder.path(attrib={"fill": get_color("logo.purple")}))

    return result
