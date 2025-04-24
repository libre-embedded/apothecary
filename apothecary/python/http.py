"""
A module implementing an HTTP server task using Python's built-in
implementation.
"""

# third-party
from runtimepy.net.arbiter.task import TaskFactory

# internal
from apothecary.subprocess.task import ProcessTask


class PythonHttpTask(ProcessTask):
    """
    A class implementing an interface for 'python -m http.server' commands.
    """

    exec_args = ["python", "-m", "http.server"]


class PythonHttp(TaskFactory[PythonHttpTask]):
    """A sample-task application factory."""

    kind = PythonHttpTask
