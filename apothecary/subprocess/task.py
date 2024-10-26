"""
A module implementing a subprocess-monitoring task.
"""

# built-in
from argparse import Namespace
from asyncio import Queue, get_running_loop
import os
from signal import Signals
from typing import Any, Optional

# third-party
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.mixins.async_command import AsyncCommandProcessingMixin
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.arbiter.task import ArbiterTask, TaskFactory
from runtimepy.subprocess.protocol import RuntimepySubprocessProtocol
from vcorelib.paths.find import PACKAGE_SEARCH
from vcorelib.platform import reconcile_platform

# internal
from apothecary import PKG_NAME
from apothecary.libre_embedded.constants import LIBRE_BIN
from apothecary.subprocess.enums import (
    ProcessAction,
    ProcessState,
    register_signals,
)

# Add this package to search path.
if PKG_NAME not in PACKAGE_SEARCH:
    PACKAGE_SEARCH.insert(0, PKG_NAME)


async def runtimepy_exec(*args: str, **kwargs) -> RuntimepySubprocessProtocol:
    """Create a subprocess-protocol instance for an 'exec' invocation."""

    program, list_args = reconcile_platform(args[0], args[1:])

    return (
        await get_running_loop().subprocess_exec(
            RuntimepySubprocessProtocol, program, *list_args, **kwargs
        )
    )[1]


class ProcessTask(ArbiterTask, AsyncCommandProcessingMixin):
    """A task that manages a command-line invocation."""

    stdout_queue: Optional[Queue[bytes]]
    stderr_queue: Optional[Queue[bytes]]
    protocol: Optional[RuntimepySubprocessProtocol]

    actions: list[ProcessAction]

    # Sub classes should set these, need to make some dummy program for
    # testing.
    exec_args: list[str] = [
        str(LIBRE_BIN.joinpath("sample_program.py")),
        "asdf",
    ]
    exec_kwargs: dict[str, Any] = {}

    @property
    def current_state(self) -> ProcessState:
        """Get the current process state."""

        return ProcessState(
            self.env.value("state", resolve_enum=False),  # type: ignore
        )

    async def _start_process(self) -> None:
        """Handle starting the process."""

        # Bug prevention.
        assert self.stdout_queue is None
        assert self.stderr_queue is None

        self.stdout_queue = Queue()
        self.stderr_queue = Queue()
        self.protocol = await runtimepy_exec(
            *self.exec_args, **self.exec_kwargs
        )
        self.protocol.stdout_queue = self.stdout_queue
        self.protocol.stderr_queue = self.stderr_queue

        # Update state.
        self.env.set("state", "running")
        self.env.set("pid", self.protocol.pid)

    async def handle_action(self, action: ProcessAction) -> None:
        """Handle a process action."""

        match action:
            case ProcessAction.START:
                if self.current_state == ProcessState.RUNNING:
                    # custom log-level channel for this
                    self.logger.warning("Couldn't 'start' - already running.")
                    return

                await self._start_process()

            case ProcessAction.KILL:
                if self.current_state != ProcessState.RUNNING:
                    # custom log-level channel for this
                    self.logger.warning("Couldn't 'kill' - not running.")
                    return

                assert self.protocol is not None

                sig: int = self.env.value(  # type: ignore
                    "kill_signal",
                    resolve_enum=False,
                )
                self.logger.info(
                    "Sending signal %d (%s) to",
                    sig,
                    self.env.value("kill_signal"),
                )

                # Send signal.
                os.kill(self.protocol.pid, sig)

            case _:
                self.logger.error("Action '%s' not handled.", action)

    async def init(self, app: AppInfo) -> None:
        """Initialize this task with application information."""

        await super().init(app)

        self.stdout_queue = None
        self.stderr_queue = None
        self.protocol = None
        self.actions = []

        self.env.int_channel(
            "state",
            enum=ProcessState.register_enum(self.env.enums),
            description="Current process state.",
        )

        self.env.int_channel(
            "pid", "int32", description="Current process identifier."
        )
        self.env.set("pid", -1)

        register_signals(self.env.enums)
        self.env.int_channel(
            "kill_signal",
            commandable=True,
            enum="Signals",
            default=Signals.SIGINT,
            description="Signal that will be sent for 'kill' commands.",
        )

        self.env.int_channel(
            "start_time_ns",
            "uint64",
            description="Nanosecond timestamp that the process started.",
        )

        # start time
        # elapsed time
        # pid
        # latest exit code

        # process stats (where can we get this?)

        async def kill(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Handle a 'kill' command."""
            self.actions.append(ProcessAction.KILL)

        async def start(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Handle a 'start' command."""
            self.actions.append(ProcessAction.START)

        async def restart(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Handle a 'restart' command."""
            await kill(_, __)
            await start(_, __)

        async def send_stdin(
            args: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Handle a 'send_stdin' command."""

            if self.current_state != ProcessState.RUNNING:
                self.logger.warning("Couldn't 'send_stdin' - not running.")
                return

            # should just handle this right here
            print(args)

        async def remind(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Handle a 'remind' command."""

            # * remind what the CLI invocation is (don't expose any way to
            #   change) should also show basic human-readable stats

        async def write_eof(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Handle a 'write_eof' command."""

            if self.protocol is not None:
                if self.protocol.stdin.can_write_eof():
                    self.logger.info("Writing EOF to %d.", self.protocol.pid)
                    self.protocol.stdin.write_eof()

        self._setup_async_commands(
            start, kill, restart, send_stdin, remind, write_eof
        )

        # Check for auto-start.

    async def dispatch(self) -> bool:
        """Dispatch an iteration of this task."""

        self._poll_queues()

        # Poll process status.
        if self.current_state == ProcessState.RUNNING:
            assert self.protocol is not None
            if self.protocol.exited.is_set():
                self.protocol.transport.close()

                # exit code, uptime?

                # Clean up.
                self.protocol = None
                self.env.set("pid", -1)
                self.env.set("state", "exited")

                # Check that queues are 'None' ?

        # Only process one action per iteration.
        if self.actions:
            await self.handle_action(self.actions.pop(0))

        return True

    def _poll_queues(self) -> None:
        """Poll stdout and stderr queues."""

        # Handle stdout.
        queue = self.stdout_queue
        if queue is not None:
            while not queue.empty():
                # byte stats here
                data = queue.get_nowait()
                if data:
                    for line in data.decode().splitlines():
                        self.logger.info("stdout - %s", line)
                else:
                    self.logger.info("'stdout' ended.")
                    self.stdout_queue = None

        # Handle stderr.
        queue = self.stderr_queue
        if queue is not None:
            while not queue.empty():
                # byte stats here
                data = queue.get_nowait()
                if data:
                    for line in data.decode().splitlines():
                        self.logger.info("stderr - %s", line)
                else:
                    self.logger.info("'stderr' ended.")
                    self.stderr_queue = None


class Process(TaskFactory[ProcessTask]):
    """A sample-task application factory."""

    kind = ProcessTask
