"""
A module implementing unix socket communication interfaces.
"""

# built-in
import asyncio

# third-party
from runtimepy.net.arbiter import AppInfo

# internal
from apothecary.subprocess.wigwam.base import WigwamTask
from apothecary.subprocess.wigwam.boot import WigwamInterface


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]
    wigwam = await WigwamInterface.boot(task)

    # Wait for process to exit.
    idx = 1
    while task.running:
        wigwam.transport.sendto(f"hello, world! ({idx})".encode())

        while not wigwam.queue.empty():
            data = wigwam.queue.get_nowait()
            app.logger.info("message: %s", data)

        idx += 1
        await asyncio.sleep(1.0)

    return 0
