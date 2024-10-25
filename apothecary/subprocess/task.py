"""
A module implementing a subprocess-monitoring task.
"""

# built-in
from argparse import Namespace
from asyncio import Queue, get_running_loop
from typing import Any, Optional

# third-party
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.enum.registry import RuntimeIntEnum
from runtimepy.mixins.async_command import AsyncCommandProcessingMixin
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.arbiter.task import ArbiterTask, TaskFactory
from runtimepy.subprocess.protocol import RuntimepySubprocessProtocol
from vcorelib.platform import reconcile_platform


class ProcessState(RuntimeIntEnum):
    """An enumeration of possible process states."""

    INIT = 0

    RUNNING = 1
    EXITED = 2


class ProcessAction(RuntimeIntEnum):
    """An enumeration of possible process interactions."""

    NOOP = 0

    START = 1
    KILL = 2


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

    # Sub classes should set these.
    exec_args: list[str] = ["ls", "-lat"]
    exec_kwargs: dict[str, Any] = {}

    @property
    def current_state(self) -> ProcessState:
        """Get the current process state."""

        return ProcessState(
            self.env.value("state", resolve_enum=False),  # type: ignore
        )

    async def handle_action(self, action: ProcessAction) -> None:
        """Handle a process action."""

        match action:
            case ProcessAction.START:
                if self.current_state == ProcessState.RUNNING:
                    self.logger.warning("Couldn't 'start' - already running.")
                    return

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

                # Update base primitives (including current state).
                # Should this be handled by the 'status' pass in sync loop?
                self.env.set("state", "RUNNING")

            case ProcessAction.KILL:
                if self.current_state != ProcessState.RUNNING:
                    self.logger.warning("Couldn't 'kill' - not running.")
                    return

                # attempt to stop proc (get curr 'kill' value, send)

            case _:
                print("yup")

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
        # start time
        # elapsed time
        # pid
        # latest exit code

        # enum for OS signal (commandable signal send)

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

        self._setup_async_commands(kill, start, restart, send_stdin, remind)

        # Check for auto-start.

    async def dispatch(self) -> bool:
        """Dispatch an iteration of this task."""

        self._poll_queues()

        # Only process one action per iteration.
        if self.actions:
            await self.handle_action(self.actions.pop(0))

        # Poll process status.

        return True

    def _poll_queues(self) -> None:
        """Poll stdout and stderr queues."""

        # Handle stdout.
        queue = self.stdout_queue
        if queue is not None:
            while not queue.empty():
                data = queue.get_nowait()
                if data:
                    self.logger.info("stdout - %s", data.decode())
                else:
                    self.logger.info("'stdout' ended.")
                    self.stdout_queue = None

        # Handle stderr.
        queue = self.stderr_queue
        if queue is not None:
            while not queue.empty():
                data = queue.get_nowait()
                if data:
                    self.logger.info("stderr - %s", data.decode())
                else:
                    self.logger.info("'stderr' ended.")
                    self.stderr_queue = None


class Process(TaskFactory[ProcessTask]):
    """A sample-task application factory."""

    kind = ProcessTask
