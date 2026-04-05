"""
A module implementing a Linux housekeeping task.
"""

# built-in
from argparse import Namespace
import asyncio
import os
from pathlib import Path
from typing import Optional

# third-party
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.mixins.async_command import AsyncCommandProcessingMixin
from runtimepy.mixins.logging import LogCaptureMixin
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.arbiter.task import ArbiterTask, TaskFactory
from vcorelib.asyncio.cli import run_command

# internal
from apothecary.linux.keyboard import setup_keyboard_toggle
from apothecary.linux.pid import pgrep
from apothecary.linux.proc.loadavg import setup_loadavg
from apothecary.linux.proc.meminfo import setup_meminfo
from apothecary.linux.proc.stat import ProcessState, setup_stat
from apothecary.linux.proc.uptime import setup_uptime
from apothecary.linux.sys.backlight import setup_backlight_controllers
from apothecary.linux.sys.thermal import setup_thermal_controllers
from apothecary.util import AsyncPollable


def is_rpi() -> bool:
    """
    Check if this platform is a Raspberry Pi (currently relies on hostname
    convention).
    """
    return "rpi" in os.uname().nodename


class LinuxTask(ArbiterTask, LogCaptureMixin, AsyncCommandProcessingMixin):
    """A base raspberry pi housekeeping task."""

    to_poll: list[AsyncPollable]

    # Monitoring the system log.
    safe_to_log = False

    async def init(self, app: AppInfo) -> None:
        """Initialize this task with application information."""

        await super().init(app)
        self.to_poll = []

        # Wait for daemons to start if requested.
        daemon: str
        for daemon in self.config.get("wait_for_daemons", []):  # type: ignore
            while not await pgrep(self.logger, daemon):
                await asyncio.sleep(0.5)

        async def hide_mouse(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Hide mouse on current Raspberry Pi platform."""

            await run_command(
                self.logger,
                "/usr/local/bin/wlrctl",
                "pointer",
                "move",
                "-1280",
                "800",
                env={"XDG_RUNTIME_DIR": "/run/user/1000"},
            )

        cmds = []
        if is_rpi():
            cmds.append(hide_mouse)
        self._setup_async_commands(*cmds)

        # Register Linux integrations.
        await setup_keyboard_toggle(self.logger, self.env)
        await setup_backlight_controllers(self.logger, self.env)
        self.to_poll += await setup_thermal_controllers(self.logger, self.env)
        self.to_poll.append(await setup_loadavg(self.logger, self.env))
        self.to_poll.append(await setup_uptime(self.logger, self.env))

        # Compute bandwidth stats.
        ProcessState.register_enum(self.env.enums)
        self.to_poll.append(await setup_stat(self.logger, self.env))
        self.to_poll.append(
            await setup_stat(self.logger, self.env, str(os.getpid()))
        )

        self.to_poll.append(await setup_meminfo(self.logger, self.env))

        # get current process's stats (config option?)

        # network interface stats: /sys/class/net/<inst>/statistics/*

        # System log monitoring.
        await self.init_log_capture(
            app.stack, [("info", Path(os.sep, "var", "log", "syslog"))]
        )

    async def dispatch(self) -> bool:
        """Dispatch an iteration of this task."""

        # Poll integrations.
        await asyncio.gather(
            self.dispatch_log_capture(), *(x.poll() for x in self.to_poll)
        )

        return True


class Linux(TaskFactory[LinuxTask]):
    """A Linux task factory."""

    kind = LinuxTask


async def file_watch(app: AppInfo) -> int:
    """
    An implementation for testing behaviors when attempting to watch
    text-file contents.
    """

    # get the 'linux' task

    # create a temp file, register it to task log watching
    await app.stop.wait()

    return 0
