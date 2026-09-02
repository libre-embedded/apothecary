"""
A module implementing interfaces for generating animated border videos.
"""

# built-in
from typing import Any, Iterator

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.element import Element

# internal
from apothecary.audio.sample import FrameDataGenerator
from apothecary.svgen.symbols.border import gradient_border


def animated_border_config(
    viewbox: ViewBox, config: dict[str, Any]
) -> Iterator[Element]:
    """Create logo elements."""

    defs, children = gradient_border(viewbox, config)
    yield Element(tag="defs", children=defs)
    yield from children


def border_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        scalar = 0.75

        return {
            "opacity": ((volume - 0.5) * scalar) + 0.5,
            "gradient_magnitude": balance * scalar,
        }

    return frame_data
