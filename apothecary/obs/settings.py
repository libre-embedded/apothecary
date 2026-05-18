"""
A module implementing OBS-settings management interfaces.
"""

# built-in
import asyncio
from enum import Enum, auto
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.obs.film import ObsFilm


class VideoType(Enum):
    """An enumeration for different OBS base canvas configurations."""

    STANDARD = auto()
    # Four-scene view for transition workflow.
    FOURK = auto()
    # Half-screen gameplay shorts.
    HALF_SHORT = auto()
    # Music video shorts.
    FULL_SHORT = auto()
    # Audio recording.
    MINI = auto()
    # For viewing duo footage as a double-wide canvas.
    DOUBLE = auto()

    @property
    def aspect_str(self) -> str:
        """Get an aspect-ratio string for this video type."""

        numerator = 16
        denominator = 9

        match self:
            case VideoType.HALF_SHORT:
                numerator //= 2
            case VideoType.FULL_SHORT:
                denominator, numerator = numerator, denominator
            case VideoType.DOUBLE:
                numerator *= 2

        return f"{numerator}x{denominator}"

    def width_height(self, app: AppInfo) -> tuple[int, int]:
        """Get video settings based on video type."""

        width = app.config_param("canvas_width", 0, strict=True)
        height = app.config_param("canvas_height", 0, strict=True)
        match self:
            case VideoType.FOURK:
                height *= 2
                width *= 2
            case VideoType.HALF_SHORT:
                width //= 2
            case VideoType.FULL_SHORT:
                height, width = width, height
            case VideoType.MINI:
                width //= 2
                height //= 2
            case VideoType.DOUBLE:
                width *= 2
        return width, height

    def video_settings(self, app: AppInfo) -> dict[str, Any]:
        """Get video settings based on video type."""

        base = {"fpsDenominator": 1}  # always integer fps
        base["fpsNumerator"] = app.config_param("fps", 0, strict=True)

        base["baseWidth"], base["baseHeight"] = self.width_height(app)
        # Never scale canvas.
        base["outputHeight"] = base["baseHeight"]
        base["outputWidth"] = base["baseWidth"]

        return base

    async def apply(self, app: AppInfo, film: ObsFilm) -> dict[str, Any]:
        """Apply video settings to a film, returns settings applied."""

        assert film.video_settings, "film not initialized"

        settings = self.video_settings(app)

        # Apply settings if necessary.
        if settings != film.video_settings:
            await asyncio.sleep(1)
            await film.conn.obs_request("SetVideoSettings", data=settings)
            await asyncio.sleep(2)
            await film.get_video_settings(log=False)

        assert settings == film.video_settings, (settings, film.video_settings)

        return settings
