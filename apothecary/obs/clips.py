"""
A module implementing interfaces for capturing sub-clips with OBS.
"""

# built-in
from argparse import Namespace
import asyncio
from pathlib import Path
from typing import Optional, cast

# third-party
from runtimepy.channel.environment.base import FieldOrChannel
from runtimepy.channel.environment.command.parser import ChannelCommand
from runtimepy.net.arbiter.info import AppInfo, RuntimeStruct
from runtimepy.primitives import Uint8, Uint32
from vcorelib.dict import GenericStrDict
from vcorelib.io import ARBITER, DEFAULT_INCLUDES_KEY
from vcorelib.io.bus import BUS
from vcorelib.logging import LoggerType
from vcorelib.math import nano_str
from vcorelib.math.constants import to_nanos
from vcorelib.paths import find_file

# internal
from apothecary import PKG_NAME
from apothecary.obs import ObsWebsocketConnection, build_media_input_action
from apothecary.obs.context import (
    app_windows_common,
    app_windows_prefix,
    common_overlay_path,
    obs_asset_path,
)
from apothecary.obs.film import PAUSE, PLAY, AudioMonitorType, ObsFilm
from apothecary.obs.settings import VideoType

SCENE = "clips"


class ClipCollector:
    """An interface for collecting clip timestamps with OBS."""

    def __init__(self, app: AppInfo, *parts: str) -> None:
        """Initialize this instance."""

        self.overlay = common_overlay_path(app)
        self.assets = obs_asset_path(app, *parts)
        self.overlay_windows = app_windows_common(app) + self.overlay.name
        self.assets_windows = app_windows_prefix(app)

        self.sources: dict[str, tuple[Path, str]] = {}
        self.sources_list: list[str] = []
        self.source_idx: int = 0

        # Process sources.
        for item in sorted(self.assets.iterdir()):
            key = item.with_suffix("").name
            self.sources[key] = (
                item,
                self.assets_windows + item.name,
            )
            self.sources_list.append(key)
            if not hasattr(self, "current"):
                self.current = key

        app.logger.info("%d video sources found.", len(self.sources))
        app.logger.info("Current source: %s.", self.current)

    def next_source(self) -> bool:
        """Go to the next source."""

        result = False

        new_idx = self.source_idx + 1
        result = new_idx < len(self.sources_list)
        if result:
            self.source_idx = new_idx
            self.current = self.sources_list[self.source_idx]
            assert self.current in self.sources

        return result

    def prev_source(self) -> bool:
        """Go to the next source."""

        result = False

        new_idx = self.source_idx - 1
        result = new_idx >= 0
        if result:
            self.source_idx = new_idx
            self.current = self.sources_list[self.source_idx]
            assert self.current in self.sources

        return result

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


CURSOR_ERROR_MAX_MS = 50
CURSOR_INCR_AMOUNT = 2150  # ~128 frame minimum it seems


def count_clips(
    fps: int, *clips: tuple[int, int], logger: LoggerType = None
) -> float:
    """Count configured clip duration."""

    duration = 0.0
    for idx, segment in enumerate(clips):
        current = segment[1] - segment[0]
        duration += current
        if logger is not None:
            logger.info(
                "%d (%d) - %ss (%d frames)",
                idx,
                round((segment[0] / fps) * 1000),
                nano_str(to_nanos(current / fps), True),
                current,
            )

    # convert to seconds
    duration /= fps

    if logger is not None:
        logger.info(
            "Total clip time: %ss.", nano_str(to_nanos(duration), True)
        )

    return duration


class ObsClips(RuntimeStruct):
    """A struct implementing garbage-collection interfaces."""

    collector: ClipCollector
    exit: asyncio.Event
    film: ObsFilm
    fps: int
    cursor: Uint32
    sources: list[str]
    playing: bool
    cursor_scalar: Uint8
    kind: VideoType
    clips: list[tuple[int, int]]

    async def pause(self) -> None:
        """Pause media."""

        await self.film.conn.batch(
            *(build_media_input_action(PAUSE, name=x)[1] for x in self.sources)
        )
        self.playing = False

        await self.update_cursor_info()

    async def play(self) -> None:
        """Resume playing of media."""

        await self.update_cursor_info()

        await self.film.conn.batch(
            *(build_media_input_action(PLAY, name=x)[1] for x in self.sources)
        )
        self.playing = True

    async def toggle(self) -> None:
        """Toggle media playing state."""

        if self.playing:
            await self.pause()
        else:
            await self.play()

    def count_clips(self) -> tuple[int, int]:
        """Count clip durations and log information."""

        config = ARBITER.decode(
            find_file(
                f"package://{PKG_NAME}/obs_projects"
                f"/{self.collector.assets.name}.yaml",
                strict=True,
                logger=self.logger,
            ),
            logger=self.logger,
            require_success=True,
            includes_key=DEFAULT_INCLUDES_KEY,
        ).data["config"]

        self.clips = config["clips"]  # type: ignore

        count_clips(self.fps, *self.clips, logger=self.logger)

        if not self.clips:
            return 0, 0

        return self.clips[0][0], self.clips[-1][1]

    def init_env(self) -> None:  # pylint: disable=too-many-statements
        """Initialize this sample environment."""

        if self.app.config.get("disable_viewer"):
            return

        self.clips = [(0, 0)]
        self.collector = ClipCollector(
            self.app, *self.config.get("path", ["cod", "raw"])  # type: ignore
        )
        self.exit = asyncio.Event()
        register_app_exit(self.exit)
        self.film = ObsFilm(
            self.app.stack, self.app.single(kind=ObsWebsocketConnection)
        )
        self.kind = VideoType[
            cast(str, self.config.get("video_type", "standard")).upper()
        ]

        self.fps = self.app.config_param("fps", 0, strict=True)
        self.playing = False
        self.sources = []

        async def do_exit(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the exit signal."""
            self.exit.set()

        async def play(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the exit signal."""
            await self.play()

        async def pause(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the exit signal."""
            await self.pause()

        async def toggle(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the exit signal."""
            await self.toggle()

        async def cursor(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the cursor position."""
            await self.set_cursor()

        async def count(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Set the cursor position."""
            self.count_clips()

        self._setup_async_commands(do_exit, play, pause, cursor, toggle, count)

        self.cursor_scalar = Uint8()
        self.env.int_channel(
            "cursor_scalar", self.cursor_scalar, commandable=True, default=1
        )

        async def clips_handler(payload: GenericStrDict) -> None:
            """Handle a bus message."""

            amount = CURSOR_INCR_AMOUNT * self.cursor_scalar.value

            current: int = self.env.value("clip_cursor")  # type: ignore

            self.logger.debug(payload)

            if payload.get("toggle"):
                await self.toggle()

            if payload.get("decrement"):
                self.cursor.value = max(current - amount, 0)
            elif payload.get("increment"):
                self.cursor.value = current + amount

            if payload.get("previous"):
                if self.collector.prev_source():
                    payload["reset"] = True
            elif payload.get("next"):
                if self.collector.next_source():
                    payload["reset"] = True

            if payload.get("reset"):
                self.cursor.value = 0
                await self.refresh_sources()

            if payload.get("count"):
                first_frame, last_frame = self.count_clips()
                if payload.get("goto_end"):
                    self.cursor.value = int(last_frame * 1000 / self.fps)
                if payload.get("goto_start"):
                    self.cursor.value = int(first_frame * 1000 / self.fps)

        BUS.register_ro("clips", clips_handler)

        self.cursor = Uint32()
        self.env.int_channel(
            "cursor", self.cursor, commandable=True, default=0
        )

        def cursor_update(_: int, __: int) -> None:
            """Run cursor command when the cursor primitive changes."""

            # The async command processing mixin should have a method for doing
            # this at some point.
            self.outgoing_commands.put_nowait(
                (
                    Namespace(
                        command=ChannelCommand.CUSTOM,
                        force=False,
                        remote=False,
                        env="default",
                        channel="cursor",
                        extra=[],
                    ),
                    None,
                )
            )

        self.cursor.register_callback(cursor_update)

        self.env.int_channel("clip_cursor", Uint32())
        self.env.int_channel("clip_duration", Uint32())
        self.env.int_channel("overlay_cursor", Uint32())

    async def async_init_env(self) -> None:
        """Initialize this environment."""

        if self.app.config.get("disable_viewer"):
            return

        await self.film.init()

        await self.kind.apply(self.app, self.film)

        await self.film.add_scene(SCENE, switch=True)
        await self.refresh_sources()

    async def refresh_sources(self) -> None:
        """Add video sources to the scene based on the current clip."""

        # Remove possible existing inputs.
        for source in [*self.sources, "text"]:
            await self.film.conn.obs_request(
                "RemoveInput", data={"inputName": source}
            )

        # Avoid race.
        await asyncio.sleep(0.5)

        source = "clip"
        await self.film.create_input(
            source,
            "ffmpeg_source",
            scene=SCENE,
            local_file=self.collector.current_windows,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
            tracks=[1],
            volume=0.5,
            lock=True,
            balance=0 if self.kind is VideoType.DOUBLE else None,
        )
        self.sources.append(source)

        text_kind = "text_gdiplus_v3"
        if text_kind in self.film.input_kinds:
            _, item_id = await self.film.create_input(
                "text",
                text_kind,
                scene=SCENE,
                mute=True,
                tracks=[],
                color=4278255360,  # 0xff00ff00
                font={
                    "face": "Cascadia Code",
                    "flags": 0,
                    "size": 48,
                    "style": "Regular",
                },
                opacity=60,
                text=self.collector.current,
            )
            await self.film.set_transform(
                item_id, scene=SCENE, positionX=32, positionY=32, lock=True
            )

        x_offset = self.kind.width_height(self.app)[0] // 2

        if self.kind is VideoType.DOUBLE and self.collector.next_source():
            source = "clip1"
            _, item_id = await self.film.create_input(
                source,
                "ffmpeg_source",
                scene=SCENE,
                local_file=self.collector.current_windows,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
                tracks=[1],
                volume=0.5,
                balance=1,
            )
            await self.film.set_transform(
                item_id, scene=SCENE, positionX=x_offset, lock=True
            )
            self.sources.append(source)

            if text_kind in self.film.input_kinds:
                _, item_id = await self.film.create_input(
                    "text1",
                    "text_gdiplus_v3",
                    scene=SCENE,
                    mute=True,
                    tracks=[],
                    color=4278255360,  # 0xff00ff00
                    font={
                        "face": "Cascadia Code",
                        "flags": 0,
                        "size": 48,
                        "style": "Regular",
                    },
                    opacity=60,
                    text=self.collector.current,
                )
                await self.film.set_transform(
                    item_id,
                    scene=SCENE,
                    positionX=32 + x_offset,
                    positionY=32,
                    lock=True,
                )

        source = "overlay"
        _, item_id = await self.film.create_input(
            source,
            "ffmpeg_source",
            scene=SCENE,
            local_file=self.collector.overlay_windows,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            tracks=[],
            lock=self.kind is not VideoType.DOUBLE,
        )
        if self.kind is VideoType.DOUBLE:
            await self.film.set_transform(
                item_id,
                scene=SCENE,
                positionX=x_offset // 2,
                positionY=-82,
                lock=True,
            )
        self.sources.append(source)

        await self.set_cursor()

    async def update_cursor_info(self) -> None:
        """Update current cursor information."""

        data = {}
        while "mediaCursor" not in data and "mediaDuration" not in data:
            data = await self.film.conn.obs_request(
                "GetMediaInputStatus", data={"inputName": "clip"}
            )
            await asyncio.sleep(0.1)
        self.env.set("clip_cursor", data["mediaCursor"])
        self.env.set("clip_duration", data["mediaDuration"])

        data = {}
        while "mediaCursor" not in data:
            data = await self.film.conn.obs_request(
                "GetMediaInputStatus", data={"inputName": "overlay"}
            )
            await asyncio.sleep(0.1)
        self.env.set("overlay_cursor", data["mediaCursor"])

    async def set_cursor(self) -> None:
        """Set the cursor position."""

        await self.film.pause_and_cursor(
            1,
            *self.sources,
            cursor=self.cursor.value,  # pylint: disable=no-member
        )
        await asyncio.sleep(0.1)
        await self.update_cursor_info()

        error: int = self.env.value("overlay_cursor")  # type: ignore
        cursor: int = self.env.value("cursor")  # type: ignore
        error -= cursor

        # Adjust cursor if necessary.
        if abs(error) > CURSOR_ERROR_MAX_MS:
            self.logger.info("Adjusting cursor by %d ms.", error)
            self.cursor.increment(error)

    def poll(self) -> None:
        """
        A method that other runtime entities can call to perform canonical
        updates to this struct's environment.
        """
