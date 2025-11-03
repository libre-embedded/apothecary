"""
A module implementing automation for recording sub-clips from raw recordings.
"""

# built-in
from pathlib import Path

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.obs.context import (
    app_windows_prefix,
    common_overlay_path,
    obs_asset_path,
)


class ClipCollector:
    """An interface for collecting clip timestamps with OBS."""

    def __init__(self, app: AppInfo, *parts: str) -> None:
        """Initialize this instance."""

        self.overlay = common_overlay_path(app)
        self.assets = obs_asset_path(app, *parts)
        self.overlay_windows = (
            app_windows_prefix(app, self.overlay.parent.name)
            + self.overlay.name
        )
        self.assets_windows = app_windows_prefix(
            app, self.assets.parent.name, self.assets.name
        )

        self.sources: dict[str, tuple[Path, str]] = {}

        # Process sources.
        for item in sorted(self.assets.iterdir()):
            key = item.with_suffix("").name
            self.sources[key] = (
                item,
                self.assets_windows + item.name,
            )
            if not hasattr(self, "current"):
                self.current = key

        app.logger.info("%d video sources found.", len(self.sources))
        app.logger.info("Current source: %s.", self.current)


async def process(app: AppInfo) -> int:
    """Generate multiple graphical assets."""

    collector = ClipCollector(app, "cod", "raw")
    print(collector)

    # should be able to drop into an app cli shell from here

    # start on first source, have a button to go forward and backward

    # start with just one scene, ensure GUI buttons exist for
    # pause + un-pause, pan etc (speed possible?)

    # need a basic "stop button" app GUI, make a struct for this?

    return 0
