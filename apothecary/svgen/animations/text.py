"""
A module implementing text composing interfaces.
"""

# built-in
from typing import Any

# third-party
from svgen.attribute import attributes
from svgen.attribute.viewbox import ViewBox
from svgen.cartesian.point import Point
from svgen.element import Element

# internal
from apothecary.svgen.animations import FrameDataGenerator


class Text(Element):
    """A text element."""


def compose_text(viewbox: ViewBox, config: dict[str, Any]) -> list[Element]:
    """An example function for composing a document."""

    # everything manually positioned
    del viewbox

    result: list[Element] = []

    for text in config.get("text", []):
        loc = Point(x=text.get("x", 0.0), y=text.get("y", 0.0))
        elem = Text(
            text=text["text"],
            attrib=[loc.x_attr, loc.y_attr]
            + attributes(
                {
                    "font-size": text.get(
                        "text_size", text.get("size", "1em")
                    ),
                    "opacity": text.get("opacity", 1.0),
                }
            ),
        )

        elem.style.add({"font-family": text.get("family", "CascadiaCode")})

        elem.style.add_color(
            text.get("color", "logo.purple"), **text.get("color_kwargs", {})
        )

        result.append(elem)

    return result


def overlay_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        if time_s == 0:
            return {}

        size = 32
        x_pos = (width // 2) + (size // 2)
        y_pos = height // 3

        texts = []
        for item in [
            str(round(time_s * fps)),
            f"{time_s:.3f}s",
            f"{100*percent:.3f}%",
        ]:
            texts.append(
                {
                    "text": item,
                    "x": x_pos,
                    "y": y_pos,
                    "color": "lime",
                    "size": size,
                }
            )
            y_pos += size

        return {"text": texts, "opacity": 0.6}

    return frame_data


def overlay_frame_data_meta_no_percent(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        del percent

        if time_s == 0:
            return {}

        size = 32
        x_pos = (width // 2) + (size // 2)
        y_pos = height // 3

        texts = []
        for item in [
            str(round(time_s * fps)),
            f"{time_s:.3f}s",
        ]:
            texts.append(
                {
                    "text": item,
                    "x": x_pos,
                    "y": y_pos,
                    "color": "lime",
                    "size": size,
                }
            )
            y_pos += size

        return {"text": texts, "opacity": 0.8}

    return frame_data
