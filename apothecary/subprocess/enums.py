"""
A module implementing subprocess-related enum interfaces.
"""

# built-in
from enum import IntEnum
import signal

# third-party
from runtimepy.enum import RuntimeEnum
from runtimepy.enum.registry import EnumRegistry, RuntimeIntEnum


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
    SEND_EOF = 3


def register_int_enum(enums: EnumRegistry, enum: type[IntEnum]) -> RuntimeEnum:
    """Register an integer enumeration to an enum registry."""

    result = enums.enum(
        enum.__name__,
        "int",
        items={x.name: x for x in enum},  # type: ignore
    )
    assert result is not None
    return result


def register_signals(enums: EnumRegistry) -> RuntimeEnum:
    """Register enumeration for signals."""
    return register_int_enum(enums, signal.Signals)
