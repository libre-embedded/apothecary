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


def intro_outro_linger(
    fps: int,
    data: AnimationData,
    intro_linger_s: float = None,
    outro_linger_s: float = None,
) -> AnimationData:
    """Add optional intro or outro animation frames."""

    param1 = data[0]
    param2 = data[1]

    if intro_linger_s is not None:
        intro_frames = round(fps * intro_linger_s)
        assert intro_frames > 0, intro_linger_s
        param1_first = param1[0]
        param1 = [param1_first for _ in range(intro_frames)] + param1
        param2_first = param2[0]
        param2 = [param2_first for _ in range(intro_frames)] + param2

    if outro_linger_s is not None:
        outro_frames = round(fps * outro_linger_s)
        assert outro_frames > 0, outro_linger_s
        param1_last = param1[-1]
        param1 = param1 + [param1_last for _ in range(outro_frames)]
        param2_last = param2[-1]
        param2 = param2 + [param2_last for _ in range(outro_frames)]

    return param1, param2


def time_percent(
    fps: int,
    duration_s: float,
    intro_linger_s: float = None,
    inner_linger_s: float = None,
    outro_linger_s: float = None,
    reverse: bool = False,
) -> AnimationData:
    """Get standard animation data."""

    # could attempt non-linearity at some point
    param1 = []
    param2 = []
    num_frames = round(fps * duration_s)
    frame_idx = 0
    for _ in range(num_frames + 1):
        param1.append(frame_idx / fps)  # time (seconds)
        param2.append(frame_idx / num_frames)  # percent
        frame_idx += 1

    if reverse:
        if inner_linger_s:
            for _ in range(round(inner_linger_s * fps)):
                param1.append(param1[-1])
                param2.append(param2[-1])
        for idx in reversed(range(num_frames)):
            param1.append(frame_idx / fps)
            param2.append(idx / num_frames)  # percent goes back down
            frame_idx += 1

    return intro_outro_linger(
        fps,
        (param1, param2),
        intro_linger_s=intro_linger_s,
        outro_linger_s=outro_linger_s,
    )


def flag_animation_data(
    initial: float,
    delta: float,
    time_s: float,
    frequency: float = 1,
    angle_range: int = 60,
    initial_scale: float = 0.9,
    saturation: bool = True,
    alpha: bool = True,
) -> dict[str, Any]:
    """Get animation data for the logo flag."""

    scale = initial_scale * (initial + delta)

    trig = math.sin(frequency * math.tau * time_s)

    result = {
        "offset": angle_range * trig,
        "gradient_magnitude": (initial + delta) / 2,
        "scale": scale,
        "translation": {"dx": scale * 240 * trig},
    }
    if alpha:
        result["opacity"] = initial + delta
    if saturation:
        result["color_kwargs"] = {"saturation": delta}

    return result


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


def intro_frame_data_bw_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""
        return flag_animation_data(1, -percent, time_s, saturation=False)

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


def outro_frame_data_meta_no_alpha(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""
        return flag_animation_data(0, percent, time_s, alpha=False)

    return frame_data


def outro_frame_data_bw_meta(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""
        return flag_animation_data(0, percent, time_s, saturation=False)

    return frame_data


def outro_frame_data_bw_meta_no_alpha(
    width: int, height: int, fps: int
) -> FrameDataGenerator:
    """Create a frame-config data generator method."""

    del width
    del height
    del fps

    def frame_data(time_s: float, percent: float) -> dict[str, Any]:
        """Balance and volume in 0.0-1.0 domain."""
        return flag_animation_data(
            0, percent, time_s, saturation=False, alpha=False
        )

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
            "opacity": volume,  # volume_scalar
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
