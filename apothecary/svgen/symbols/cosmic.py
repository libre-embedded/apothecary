"""
A module implementing an interface for drawing the cosmic insurgency logo.
"""

# third-party
from svgen.element.circle import Circle
from svgen.element.path import Path, PathBuilder

# internal
from apothecary.svgen import symmetrical_polar


def cosmic_logo(circle: Circle, scale: float = 1.0, **kwargs) -> Path:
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

    return builder.path(**kwargs)
