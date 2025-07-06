"""
A module implementing svgen-related interfaces.
"""

# third-party
from svgen.element.circle import Circle
from svgen.element.path import Path, PathBuilder, PathCmd


def inner_polygon(
    circle: Circle,
    count: int,
    offset: float = 0,
    radius: float = 1.0,
    **kwargs,
) -> Path:
    """Create a polygon within a circle."""

    builder = PathBuilder()

    radius *= circle.raw.radius

    builder.point(
        circle.raw.center.polar(offset, radius),
        PathCmd.MOVE,
    )

    for idx in range(count - 1):
        builder.point(
            circle.raw.center.polar(
                ((idx + 1) * (360 / count)) + offset, radius
            ),
            PathCmd.LINE,
        )

    builder.close()

    return builder.path(**kwargs)
