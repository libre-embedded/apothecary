"""
A module implementing interfaces for capturing sub-clips with OBS.
"""

# built-in
import asyncio
from pathlib import Path

# third-party
from runtimepy.net.arbiter.info import AppInfo, RuntimeStruct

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


class ObsClips(RuntimeStruct):
    """A struct implementing garbage-collection interfaces."""

    collector: ClipCollector
    exit: asyncio.Event

    def init_env(self) -> None:
        """Initialize this sample environment."""

        self.collector = ClipCollector(self.app, "cod", "raw")
        self.exit = asyncio.Event()

        # need to make an exit button that sets exit

    def poll(self) -> None:
        """
        A method that other runtime entities can call to perform canonical
        updates to this struct's environment.
        """
