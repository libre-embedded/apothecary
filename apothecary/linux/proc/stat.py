"""
A module implementing an interface for using /proc/stat data at runtime.
"""

# built-in
from enum import auto
from typing import cast

# third-party
from runtimepy.channel.environment import ChannelEnvironment
from runtimepy.enum.registry import RuntimeIntEnum
from runtimepy.primitives import Float, Uint8, UnsignedInt, create
from vcorelib.logging import LoggerType
from vcorelib.math.analysis.average import MovingAverage

# internal
from apothecary.linux.proc.file import ProcFile


class ProcessState(RuntimeIntEnum):
    """An enumeration for Linux process states (man proc_pid_stat)."""

    RUNNING = auto()
    SLEEPING = auto()
    DISK = auto()
    ZOMBIE = auto()
    SIG_STOP = auto()
    TRACE_STOP = auto()
    DEAD = auto()
    IDLE = auto()


PROC_STATE_MAP = {
    "R": ProcessState.RUNNING,
    "S": ProcessState.SLEEPING,
    "D": ProcessState.DISK,
    "Z": ProcessState.ZOMBIE,
    "T": ProcessState.SIG_STOP,
    "t": ProcessState.TRACE_STOP,
    "X": ProcessState.DEAD,
    "I": ProcessState.IDLE,
}


class Stat(ProcFile):
    """A class implementing an interface for /proc/stat."""

    idle_count: dict[str, int]
    non_idle_count: dict[str, int]

    # man 5 proc
    non_idle_idx = [1, 2, 3, 5, 6, 7, 8, 9, 10]

    util: dict[str, Float]
    util_avg: dict[str, Float]
    averages: dict[str, MovingAverage]
    is_pid_stat: bool
    state: UnsignedInt
    processor: Uint8

    async def init_env(self, env: ChannelEnvironment, *path: str) -> None:
        """Initialize a channel environment with this instance."""

        self.idle_count = {}
        self.non_idle_count = {}

        # https://stackoverflow.com/a/54001819
        # getconf CLK_TCK

        # Set up CPU utilization channels.
        self.util = {}
        self.util_avg = {}
        self.averages = {}
        self.is_pid_stat = bool(path)
        for line in await self.lines():
            parts = line.split()
            label = parts[0] if not self.is_pid_stat else path[0]

            # /proc/stat or /proc/{pid}/stat
            if label.startswith("cpu") or self.is_pid_stat:
                self.util[label] = Float()
                self.util_avg[label] = Float()
                self.averages[label] = MovingAverage()
                with env.names_pushed(label):
                    if self.is_pid_stat:
                        self.state = cast(
                            UnsignedInt, create(ProcessState.primitive())
                        )
                        env.channel("state", self.state, enum="ProcessState")
                        self.processor = Uint8()
                        env.channel("cpu", self.processor)
                    else:
                        env.float_channel("percent", kind=self.util[label])
                        env.float_channel(
                            "percent.avg", kind=self.util_avg[label]
                        )

    def update_pid_counts(self, line: list[str]) -> None:
        """Update PID-specific CPU utilization tracking."""

        # Update state.
        self.state.value = PROC_STATE_MAP[line[0]].value
        self.processor.value = int(line[36])

    def update_counts(self, line: list[str]) -> None:
        """Update CPU utilization tracking."""

        cpu = line[0]

        # Load from previous iteration.
        prev_idle = self.idle_count.setdefault(cpu, 0)
        prev_non_idle = self.non_idle_count.setdefault(cpu, 0)

        # Calculate new non-idle proportion.
        non_idle = 0
        for idx in self.non_idle_idx:
            non_idle += int(line[idx])
        self.non_idle_count[cpu] = non_idle

        # Calculate idle proportion.
        idle = int(line[4])
        self.idle_count[cpu] = idle

        idle_change = idle - prev_idle
        non_idle_change = non_idle - prev_non_idle

        total = idle_change + non_idle_change
        if total:
            raw = (non_idle_change / total) * 100
            self.util[cpu].value = raw
            self.util_avg[cpu].value = self.averages[cpu](raw)

    async def poll(self) -> None:
        """Poll this instance."""

        for line in await self.lines():
            parts = line.split()
            if self.is_pid_stat:
                self.update_pid_counts(parts[2:])
            elif parts[0].startswith("cpu"):
                self.update_counts(parts)


async def setup_stat(
    logger: LoggerType, env: ChannelEnvironment, *path: str
) -> Stat:
    """Create an uptime instance."""

    result = Stat(logger, *path, "stat")
    await result.init_env(env, *path)
    return result
