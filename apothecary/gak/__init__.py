"""
A module implementing a user interface task that consumes combat event
messages.
"""

# built-in
from argparse import Namespace
import asyncio
from pathlib import Path
from queue import Queue
from typing import Any, Iterator, Optional

# third-party
from gnomish_army_knife.database.event import CombatLogEvent
from gnomish_army_knife.database.meta import ARENAS
from gnomish_army_knife.enums.events import LogEvent
from gnomish_army_knife.net.connection import CombatLogEventConnection
from gnomish_army_knife.runtime.task import GakRuntimeTask
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.mixins.async_command import AsyncCommandProcessingMixin
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.arbiter.task import TaskFactory
from vcorelib.asyncio.cli import ProcessResult, run_command
from vcorelib.logging import LoggerType

# internal
from apothecary.obs import ObsWebsocketConnection

SOUND_BASE = Path("/opt/libre-embedded/mnt/8TB_mirrored_mechanical_0/audacity")


async def play_sound_effect(
    logger: LoggerType, name: str
) -> asyncio.Task[ProcessResult]:
    """Play a sound effect."""

    task = asyncio.create_task(
        run_command(logger, "aplay", str(SOUND_BASE.joinpath(f"{name}.wav")))
    )
    await asyncio.sleep(0)
    return task


BATTLEGROUNDS = {
    "warsong gulch",
    "warsong lumber mill",  # inside warsong gulch
    "arathi basin",
    "eye of the storm",
    "twin peaks",
    "dragonmaw stronghold",  # inside twin peaks
    "wildhammer stronghold",  # inside twin peaks
    "battle for gilneas",
    "temple of kotmogu",
    "silvershard mines",
    "deepwind gorge",
    "seething shore",
    "deephaul ravine",
}
FILM_IN_ZONE = set(x.lower() for x in ARENAS.values()) | BATTLEGROUNDS


class UiTask(GakRuntimeTask, AsyncCommandProcessingMixin):
    """A class that manages user-interface interactions."""

    queues: dict[CombatLogEventConnection, tuple[Queue[CombatLogEvent], int]]
    _obs_conns: list[ObsWebsocketConnection]

    async def init(self, app: AppInfo) -> None:
        """Initialize this task with application information."""

        await super().init(app)
        self.queues = {}
        self._obs_conns = list(app.search(kind=ObsWebsocketConnection))

        async def start_recording_all(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Hide mouse on current Raspberry Pi platform."""
            await self.start_recording()

        async def stop_recording_all(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Hide mouse on current Raspberry Pi platform."""
            await self.stop_recording()

        self._setup_async_commands(start_recording_all, stop_recording_all)

    async def start_recording(self) -> None:
        """Attempt to start recording."""

        if any(
            await asyncio.gather(
                *(x.start_recording() for x in self.obs_conns)
            )
        ):
            pass
            # await (await play_sound_effect(self.logger, "toxic_intro"))
            # await (await play_sound_effect(self.logger, "start_recording"))

    async def stop_recording(self) -> None:
        """Attempt to stop recording."""

        if any(
            await asyncio.gather(*(x.stop_recording() for x in self.obs_conns))
        ):
            pass
            # await (await play_sound_effect(self.logger, "toxic_intro"))
            # await (await play_sound_effect(self.logger, "start_recording"))

    async def handle_event(
        self, event: CombatLogEvent, tasks: list[asyncio.Task[Any]]
    ) -> None:
        """Handle a single log event."""

        to_increment = self.event_count

        match event.name:
            case LogEvent.MATCH_START:
                await self.start_recording()
                tasks.append(
                    await play_sound_effect(self.logger, "match_start")
                )

            case LogEvent.COMBATANT_INFO:
                await self.start_recording()
                # tasks.append(
                #     await play_sound_effect(
                #         self.logger, "combatant_info"
                #     )
                # )

            case LogEvent.MATCH_END:
                await self.stop_recording()
                tasks.append(await play_sound_effect(self.logger, "match_end"))

            case LogEvent.ZONE_CHANGE:
                zone = event.data[1].replace('"', "")
                self.logger.info("Detected zone change to '%s'.", zone)

                if zone.lower() in FILM_IN_ZONE:
                    await self.start_recording()
                else:
                    await self.stop_recording()

                tasks.append(
                    await play_sound_effect(self.logger, "zone_change")
                )

            case _:
                to_increment = self.ignore_count

        to_increment.increment()

    @property
    def obs_conns(self) -> Iterator[ObsWebsocketConnection]:
        """Get active OBS connections."""

        for x in self._obs_conns:
            if not x.disabled and x.identified.is_set():
                yield x

    async def dispatch(self) -> bool:
        """Dispatch an iteration of this task."""

        # Poll OBS interfaces.
        tasks: list[asyncio.Task[Any]] = [
            asyncio.create_task(x.poll()) for x in self.obs_conns
        ]

        # log some info when connection state changed

        # essentially copied from LogWriterTask
        inactive = set()
        active = set()
        for conn in self.app.conn_manager.by_type(CombatLogEventConnection):
            active.add(conn)
            if conn not in self.queues:
                queue: Queue[CombatLogEvent] = Queue()
                self.queues[conn] = (queue, conn.queue.register(queue))
                conn.logger.info("Registered as UI event stream.")
        for conn in self.queues:
            if conn not in active:
                inactive.add(conn)
        for conn in inactive:
            conn.queue.remove(self.queues[conn][1])
            del self.queues[conn]

        # Process events.
        for queue, _ in self.queues.values():
            if not queue.empty():
                # await (await play_sound_effect(self.logger, "telegram"))

                while not queue.empty():
                    # Keep event handling off for now
                    queue.get_nowait()
                    # await self.handle_event(queue.get_nowait(), tasks)

                # tasks.append(await play_sound_effect(self.logger, "stop"))

        await asyncio.gather(*tasks)

        return True


class GakUi(TaskFactory[UiTask]):
    """A class implementing a log-writer task factory."""

    kind = UiTask
