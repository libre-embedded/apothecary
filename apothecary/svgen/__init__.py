"""
A module implementing svgen-related interfaces.
"""

# third-party
from svgen.element.circle import Circle
from svgen.element.path import Path, PathBuilder, PathCmd

DEFAULT_FOREGROUND = "white"
DEFAULT_BACKGROUND = "black"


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


def symmetrical_polar(
    builder: PathBuilder,
    circle: Circle,
    *angles: tuple[float, float],
    offset: float = 0,
    base_offset: float = -90,
    scale: float = 1.0,
) -> None:
    """Create symmetrical points using polar information."""

    for idx, point in enumerate(
        [
            circle.raw.center.polar(
                base_offset + offset + angle,
                circle.raw.radius * radius * scale,
            )
            for angle, radius in angles
        ]
        + [
            circle.raw.center.polar(
                base_offset + offset - angle,
                circle.raw.radius * radius * scale,
            )
            for angle, radius in reversed(angles)
        ]
    ):
        builder.point(point, PathCmd.MOVE if idx == 0 else PathCmd.LINE)
    builder.close()
