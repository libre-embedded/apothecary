"""
A module implementing a Linux housekeeping task.
"""

# built-in
import asyncio
import os
from pathlib import Path

# third-party
from runtimepy.mixins.logging import LogCaptureMixin
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.arbiter.task import ArbiterTask, TaskFactory

# internal
from apothecary.linux.keyboard import setup_keyboard_toggle
from apothecary.linux.pid import pgrep
from apothecary.linux.proc.loadavg import setup_loadavg
from apothecary.linux.proc.meminfo import setup_meminfo
from apothecary.linux.proc.stat import setup_stat
from apothecary.linux.proc.uptime import setup_uptime
from apothecary.linux.sys.backlight import setup_backlight_controllers
from apothecary.linux.sys.thermal import setup_thermal_controllers
from apothecary.util import AsyncPollable


class LinuxTask(ArbiterTask, LogCaptureMixin):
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

        # Register Linux integrations.
        await setup_keyboard_toggle(self.logger, self.env)
        await setup_backlight_controllers(self.logger, self.env)
        self.to_poll += await setup_thermal_controllers(self.logger, self.env)
        self.to_poll.append(await setup_loadavg(self.logger, self.env))
        self.to_poll.append(await setup_uptime(self.logger, self.env))
        self.to_poll.append(await setup_stat(self.logger, self.env))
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
