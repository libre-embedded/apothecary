"""
A module implememting animation routines for the Cosmic Insurgency logo.
"""

# built-in
from typing import Any

# internal
from apothecary.svgen.animations import FrameDataGenerator


def background_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        radius = 0.75 + ((volume - 0.5) / 8)

        return {
            "lightness_bias": volume * 2 / 3,
            "r": f"{round(radius * 100)}%",
            "fx": f"{round((balance + 0.5) * 100)}%",
            "fy": f"{round((0.25 + (1.0 - volume)/2) * 100)}%",
        }

    return frame_data


def corner_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        dx = ((balance - 0.5) / 4) + (1 / 8)
        dy = -((volume - 0.5) / 4)

        return {
            "offset": 180 * balance,
            "scale": 0.5 + (volume / 2),
            "opacity": volume,  # (2 / 3) + (volume / 3)
            "gradient_magnitude": volume,
            "translation": {
                # this assumes canvas width and aspect ratio
                "dx": dx * 32.0,
                "dy": dy * 32.0,
            },
        }

    return frame_data


def border_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        return {
            "opacity": volume,
            "gradient_magnitude": balance / 2,
        }

    return frame_data


def music_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height
    del fps

    def frame_data(balance: float, volume: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        volume_scalar = ((volume - 0.5) / 2) + 0.5

        dx = ((balance - 0.5) / 4) + (1 / 8)
        dy = -((volume - 0.5) / 4)

        return {
            "offset": 180 * balance,
            "scale": volume_scalar,
            "opacity": volume,  # volume_scalar
            # only change from default
            "gradient_magnitude": volume,
            "translation": {
                # this assumes canvas width and aspect ratio
                "dx": dx * 100.0,
                "dy": dy * 100.0,
            },
        }

    return frame_data


def mono_logo_data(
    param: float, fps: int, flip_dx: bool = False
) -> dict[str, Any]:
    """Derive a frame's animation data for a mono logo animation."""

    # need to track iteration number to do a rotational velocity
    del fps

    # match stereo
    scalar = ((param - 0.5) / 2) + 0.5
    dx = (-1 if flip_dx else 1) * (param - 0.5) / 4
    dy = -((param - 0.5) / 4)

    return {
        "scale": scalar,
        "opacity": param,  # scalar
        "gradient_magnitude": param,
        "translation": {
            # this assumes canvas width and aspect ratio
            "dx": dx * 100.0,
            "dy": dy * 100.0,
        },
    }


def left_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height

    def frame_data(param: float, _: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        data = mono_logo_data(param, fps, flip_dx=True)
        data["offset"] = (-90 * param) + 45
        return data

    return frame_data


def right_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    # this is only implemented for square aspect ratio
    assert width == height

    def frame_data(_: float, param: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""

        data = mono_logo_data(param, fps)
        data["offset"] = (90 * param) - 45
        return data

    return frame_data
