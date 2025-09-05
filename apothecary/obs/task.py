"""
A module implementing an OBS task.
"""

# built-in
from argparse import Namespace
import asyncio
from typing import Iterator, Optional

# third-party
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.mixins.async_command import AsyncCommandProcessingMixin
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.arbiter.task import ArbiterTask, TaskFactory

# internal
from apothecary.obs import ObsWebsocketConnection


class ObsTask(ArbiterTask, AsyncCommandProcessingMixin):
    """A base OBS task."""

    _obs_conns: list[ObsWebsocketConnection]

    @property
    def obs_conns(self) -> Iterator[ObsWebsocketConnection]:
        """Get active OBS connections."""

        for x in self._obs_conns:
            if not x.disabled and x.identified.is_set():
                yield x

    async def init(self, app: AppInfo) -> None:
        """Initialize this task with application information."""

        await super().init(app)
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

    async def dispatch(self) -> bool:
        """Dispatch an iteration of this task."""

        await asyncio.gather(*(x.poll() for x in self.obs_conns))

        return True

    async def start_recording(self) -> None:
        """Attempt to start recording."""
        await asyncio.gather(*(x.start_recording() for x in self.obs_conns))

    async def stop_recording(self) -> None:
        """Attempt to stop recording."""
        await asyncio.gather(*(x.stop_recording() for x in self.obs_conns))


class Obs(TaskFactory[ObsTask]):
    """An OBS task factory."""

    kind = ObsTask
