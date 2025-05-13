"""
A module implementing a subprocess-monitoring task.
"""

# built-in
from argparse import Namespace
from asyncio import Queue, get_running_loop
from contextlib import suppress
import os
from signal import Signals
from typing import Any, Optional

# third-party
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.mixins.async_command import AsyncCommandProcessingMixin
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.arbiter.task import ArbiterTask, TaskFactory
from runtimepy.subprocess.protocol import RuntimepySubprocessProtocol
from vcorelib.dict.env import list_resolve_env_vars
from vcorelib.logging import LoggerType
from vcorelib.math import from_nanos, metrics_time_ns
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


async def runtimepy_exec(
    logger: LoggerType, *args: str, **kwargs
) -> RuntimepySubprocessProtocol:
    """Create a subprocess-protocol instance for an 'exec' invocation."""

    program, list_args = reconcile_platform(args[0], args[1:])

    as_list = [program, *list_args]

    logger.info("exec=['%s']", "', '".join(as_list))

    return (
        await get_running_loop().subprocess_exec(
            RuntimepySubprocessProtocol, *as_list, **kwargs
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
    extra_exec_args: list[str]
    exec_kwargs: dict[str, Any] = {}
    os_env: dict[str, str]

    # Whether or not to automatically start this process (i.e. on first task
    # iteration).
    auto_start: bool = True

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
            self.logger,
            *list_resolve_env_vars(
                [*self.exec_args, *self.extra_exec_args], env=self.os_env
            ),
            **self.exec_kwargs,
        )
        self.protocol.stdout_queue = self.stdout_queue
        self.protocol.stderr_queue = self.stderr_queue

        # Update state.
        self.env.set("state", "running")
        self.env.set("pid", self.protocol.pid)
        self.env.set("uptime", 0.0)

    async def handle_action(self, action: ProcessAction) -> None:
        """Handle a process action."""

        is_running = self.current_state == ProcessState.RUNNING

        match action:
            case ProcessAction.START:
                if is_running:
                    # custom log-level channel for this
                    self.logger.warning("Couldn't 'start' - already running.")
                    return

                await self._start_process()

            case ProcessAction.SEND_EOF:
                if self.protocol is not None:
                    if self.protocol.stdin.can_write_eof():
                        self.logger.info(
                            "Writing EOF to %d.", self.protocol.pid
                        )
                        self.protocol.stdin.write_eof()

            case ProcessAction.KILL:
                if not is_running:
                    # custom log-level channel for this
                    self.logger.warning("Couldn't 'kill' - not running.")
                    return

                assert self.protocol is not None

                sig: int = self.env.value(  # type: ignore
                    "kill_signal",
                    resolve_enum=False,
                )
                pid = self.protocol.pid
                self.logger.info(
                    "Sending signal %d (%s) to %d.",
                    sig,
                    self.env.value("kill_signal"),
                    pid,
                )

                # Send signal.
                with suppress(ProcessLookupError):
                    os.kill(pid, sig)

            case _:
                self.logger.error("Action '%s' not handled.", action)

    async def init(self, app: AppInfo) -> None:
        """Initialize this task with application information."""

        await super().init(app)

        # Load environment variables.
        self.os_env = {key: str(val) for key, val in self.app.ports.items()}
        self.os_env.update(self.config.get("env", {}))  # type: ignore
        self.logger.info("env=%s", self.os_env)

        self.extra_exec_args = [
            str(x)
            for x in self.config.get(  # type: ignore
                "extra_exec_args",
                [],
            )
        ]

        self.stdout_queue = None
        self.stderr_queue = None
        self.protocol = None

        self.actions = []
        self.auto_start = self.config.get(  # type: ignore
            "auto_start",
            self.auto_start,
        )
        if self.auto_start:
            self.actions.append(ProcessAction.START)

        # Allow controlling log levels for each output.
        self.env.int_channel(
            "stdout_level",
            enum="LogLevel",
            commandable=True,
            description="Log level for stdout received.",
        )
        self.env.set("stdout_level", "info")
        self.env.int_channel(
            "stderr_level",
            enum="LogLevel",
            commandable=True,
            description="Log level for stderr received.",
        )
        self.env.set("stderr_level", "info")

        self.env.int_channel(
            "state",
            enum=ProcessState.register_enum(self.env.enums),
            description="Current process state.",
        )

        self.env.int_channel(
            "pid", "int32", description="Current process identifier."
        )
        self.env.set("pid", -1)

        self.env.int_channel(
            "exit_code",
            "int32",
            description="Process's most recent exit code.",
        )

        register_signals(self.env.enums)
        self.env.int_channel(
            "kill_signal",
            commandable=True,
            enum="Signals",
            default=Signals.SIGINT,
            description="Signal that will be sent for 'kill' commands.",
        )

        self.env.float_channel(
            "uptime",
            "double",
            description="Uptime in seconds that the process has been running.",
        )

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

            # Handle stdin.
            to_send = " ".join(args.extra)
            assert self.protocol is not None
            self.logger.info("Sending '%s' to stdin.", to_send)
            self.protocol.stdin.write(to_send.encode())

        async def remind(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Handle a 'remind' command."""

            # * remind what the CLI invocation is (don't expose any way to
            #   change) should also show basic human-readable stats

        async def write_eof(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Handle a 'write_eof' command."""
            self.actions.append(ProcessAction.SEND_EOF)

        self._setup_async_commands(
            start, kill, restart, send_stdin, remind, write_eof
        )

    def _handle_exit(self) -> None:
        """Handle process exit detection."""

        assert self.protocol is not None

        code = self.protocol.transport.get_returncode()

        self.logger.info("Exit code: %d.", code)

        # Clean up.
        self.env.set("exit_code", code)  # type: ignore
        self.env.set("pid", -1)
        self.env.set("state", "exited")

        # Discard protocol instance.
        self.protocol.transport.close()
        self.protocol = None

        # Check that queues are 'None' ?

    async def dispatch(self) -> bool:
        """Dispatch an iteration of this task."""

        self._poll_queues()

        # Poll process status.
        if self.current_state == ProcessState.RUNNING:
            assert self.protocol is not None
            if self.protocol.exited.is_set():
                self._handle_exit()
            else:
                # Update uptime.
                self.env.set(
                    "uptime",
                    from_nanos(metrics_time_ns() - self.protocol.start_time),
                )

        # Only process one action per iteration.
        if self.actions:
            await self.handle_action(self.actions.pop(0))

        return True

    @property
    def running(self) -> bool:
        """Determine if the underlying process is still running."""
        return self.protocol is not None and not self.protocol.exited.is_set()

    async def stop_extra(self) -> None:
        """Extra actions to perform when this task is stopping."""

        # Kill the process if it's running.
        if self.current_state == ProcessState.RUNNING:
            self.actions.append(ProcessAction.SEND_EOF)

            # Reset kill value to some default here as well?
            self.actions.append(ProcessAction.KILL)

        # Ensure all actions are serviced.
        while self.actions:
            await self.dispatch()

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
                        self.logger.log(
                            int(
                                self.env.value(
                                    "stdout_level", resolve_enum=False
                                )
                            ),
                            "stdout - %s",
                            line,
                        )
                else:
                    self.logger.debug("'stdout' ended.")
                    self.stdout_queue = None

        # Handle stderr.
        queue = self.stderr_queue
        if queue is not None:
            while not queue.empty():
                # byte stats here
                data = queue.get_nowait()
                if data:
                    for line in data.decode().splitlines():
                        self.logger.log(
                            int(
                                self.env.value(
                                    "stderr_level", resolve_enum=False
                                )
                            ),
                            "stderr - %s",
                            line,
                        )
                else:
                    self.logger.debug("'stderr' ended.")
                    self.stderr_queue = None


class Process(TaskFactory[ProcessTask]):
    """A sample-task application factory."""

    kind = ProcessTask
