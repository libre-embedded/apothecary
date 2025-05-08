"""
Top-level wigwam package.
"""

# third-party
from runtimepy.net.arbiter.task import TaskFactory

# internal
from apothecary.subprocess.wigwam.base import WigwamTask


class Wigwam(TaskFactory[WigwamTask]):
    """A task factory stub."""

    kind = WigwamTask
