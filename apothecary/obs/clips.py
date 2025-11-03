"""
A module implementing interfaces for capturing sub-clips with OBS.
"""

# built-in
from argparse import Namespace
import asyncio
from pathlib import Path
from typing import Optional

# third-party
from runtimepy.channel.environment.base import FieldOrChannel
from runtimepy.net.arbiter.info import AppInfo, RuntimeStruct
from runtimepy.primitives import Uint32
from vcorelib.dict import GenericStrDict
from vcorelib.io.bus import BUS

# internal
from apothecary.obs import ObsWebsocketConnection, build_media_input_action
from apothecary.obs.context import (
    app_windows_prefix,
    common_overlay_path,
    obs_asset_path,
)
from apothecary.obs.film import PAUSE, PLAY, AudioMonitorType, ObsFilm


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

    @property
    def current_windows(self) -> str:
        """Get the current raw clip's Windows path for OBS."""
        return self.sources[self.current][1]


def register_app_exit(event: asyncio.Event) -> None:
    """Register an application exit event."""

    async def exit_handler(payload: GenericStrDict) -> None:
        """Handle a bus message."""
        if payload.get("exit"):
            event.set()

    BUS.register_ro("app", exit_handler)


class ObsClips(RuntimeStruct):
    """A struct implementing garbage-collection interfaces."""

    collector: ClipCollector
    exit: asyncio.Event
    film: ObsFilm
    fps: int
    cursor: Uint32
    sources: list[str]
    playing: bool

    def init_env(self) -> None:
        """Initialize this sample environment."""

        self.collector = ClipCollector(self.app, "cod", "raw")
        self.exit = asyncio.Event()
        register_app_exit(self.exit)
        self.film = ObsFilm(
            self.app.stack, self.app.single(kind=ObsWebsocketConnection)
        )
        self.fps = self.app.config_param("fps", 0, strict=True)
        self.playing = False

        async def do_exit(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the exit signal."""
            self.exit.set()

        self.sources = ["overlay", "clip"]

        async def play(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the exit signal."""

            await self.update_cursor_info()

            await self.film.conn.batch(
                *(
                    build_media_input_action(PLAY, name=x)[1]
                    for x in self.sources
                )
            )
            self.playing = True

        async def pause(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the exit signal."""

            await self.film.conn.batch(
                *(
                    build_media_input_action(PAUSE, name=x)[1]
                    for x in self.sources
                )
            )
            self.playing = False

            await self.update_cursor_info()

        async def toggle(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the exit signal."""

            if self.playing:
                await pause(_, __)
            else:
                await play(_, __)

        async def cursor(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the cursor position."""
            await self.set_cursor()

        self._setup_async_commands(do_exit, play, pause, cursor, toggle)

        async def clips_handler(payload: GenericStrDict) -> None:
            """Handle a bus message."""

            # handle button presses
            del payload

        BUS.register_ro("clips", clips_handler)

        self.cursor = Uint32()
        self.env.int_channel(
            "cursor", self.cursor, commandable=True, default=0
        )
        self.env.int_channel("clip_cursor", Uint32())
        self.env.int_channel("overlay_cursor", Uint32())

    async def async_init_env(self) -> None:
        """Initialize this environment."""

        await self.film.init()
        await self.film.add_scene("clips", switch=True)

        await self.film.create_input(
            "clip",
            "ffmpeg_source",
            scene="clips",
            local_file=self.collector.current_windows,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
            tracks=[1],
            lock=True,
        )
        await self.film.create_input(
            "overlay",
            "ffmpeg_source",
            scene="clips",
            local_file=self.collector.overlay_windows,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
            lock=True,
        )

        await self.set_cursor()

    async def update_cursor_info(self) -> None:
        """Update current cursor information."""

        data = await self.film.conn.obs_request(
            "GetMediaInputStatus", data={"inputName": "clip"}
        )
        self.env.set("clip_cursor", data["mediaCursor"])
        data = await self.film.conn.obs_request(
            "GetMediaInputStatus", data={"inputName": "overlay"}
        )
        self.env.set("overlay_cursor", data["mediaCursor"])

    async def set_cursor(self) -> None:
        """Set the cursor position."""

        # Try to always seek forward.
        await self.film.pause_and_cursor(0, *self.sources)
        val = self.cursor.value  # pylint: disable=no-member
        if val > 0:
            await self.film.pause_and_cursor(0, *self.sources, cursor=val)

        await self.update_cursor_info()

    def poll(self) -> None:
        """
        A method that other runtime entities can call to perform canonical
        updates to this struct's environment.
        """
