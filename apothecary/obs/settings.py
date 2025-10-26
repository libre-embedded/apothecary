"""
A module implementing OBS-settings management interfaces.
"""

# built-in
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

    def video_settings(self, app: AppInfo) -> dict[str, Any]:
        """Get video settings based on video type."""

        base = {"fpsDenominator": 1}  # always integer fps
        base["fpsNumerator"] = app.config_param("fps", 0, strict=True)

        # Standard as base.
        base["baseWidth"] = app.config_param("canvas_width", 0, strict=True)
        base["baseHeight"] = app.config_param("canvas_height", 0, strict=True)
        match self:
            case VideoType.FOURK:
                base["baseHeight"] *= 2
                base["baseWidth"] *= 2
            case VideoType.HALF_SHORT:
                base["baseWidth"] //= 2
            case VideoType.FULL_SHORT:
                tmp = base["baseHeight"]
                base["baseHeight"] = base["baseWidth"]
                base["baseWidth"] = tmp
            case VideoType.MINI:
                base["baseWidth"] //= 2
                base["baseHeight"] //= 2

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
            await film.conn.obs_request("SetVideoSettings", data=settings)
            await film.get_video_settings(log=False)

        assert settings == film.video_settings, (settings, film.video_settings)

        return settings
