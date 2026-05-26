"""
A module implementing configuration-related interfaces for audio.
"""

# built-in
from typing import Optional

# third-party
from runtimepy.net.arbiter.info import AppInfo


def game_volume(app: AppInfo) -> Optional[float]:
    """Get game volume parameter."""

    volume = app.config_param("game_volume", None)
    if volume is not None:
        volume += app.config_param("game_volume_offset", 0.0)
    return volume
