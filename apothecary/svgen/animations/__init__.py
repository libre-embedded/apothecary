"""
A module implementing svgen animation interfaces.
"""

# built-in
import math
from typing import Any, Callable

FrameDataGenerator = Callable[[float, float], dict[str, Any]]
FrameDataGeneratorMeta = Callable[[int, int, int], FrameDataGenerator]

# param1/param2 or  balance/volume
AnimationData = tuple[list[float], list[float]]


def time_percent(fps: int, duration_s: float) -> AnimationData:
    """Get standard animation data."""

    num_frames = round(fps * duration_s)

    param1 = []
    param2 = []
    for idx in range(num_frames):
        # time (seconds)
        param1.append(idx / fps)

        # percent
        param2.append(idx / num_frames)

    return param1, param2


def flag_animation_data(
    initial: float,
    delta: float,
    time_s: float,
    frequency: float = 1,
    angle_range: int = 60,
    initial_scale: float = 0.9,
) -> dict[str, Any]:
    """Get animation data for the logo flag."""

    scale = initial_scale * (initial + delta)

    trig = math.sin(frequency * math.tau * time_s)

    return {
        "offset": angle_range * trig,
        "opacity": initial + delta,
        "gradient_magnitude": (initial + delta) / 2,
        "scale": scale,
        "color_kwargs": {"saturation": delta},
        "translation": {"dx": scale * 240 * trig},
    }


def intro_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""
        return flag_animation_data(1, -percent, time_s)

    return frame_data


def outro_frame_data_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""
        return flag_animation_data(0, percent, time_s)

    return frame_data


def default_frame_data_meta(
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
            "opacity": volume_scalar,
            "gradient_magnitude": volume / 2,
            "translation": {
                # this assumes canvas width and aspect ratio
                "dx": dx * 100.0,
                "dy": dy * 100.0,
            },
            # nothing can render these yet
            # "circle": {"shadow": {"stdDeviation": volume * 3}},
        }

    return frame_data
