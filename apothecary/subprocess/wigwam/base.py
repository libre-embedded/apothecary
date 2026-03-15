"""
A module implementing process tasks for individual programs.
"""

# built-in
from io import BytesIO
from pathlib import Path

# third-party
from runtimepy.codec.protocol import Protocol

# internal
from apothecary.libre_embedded.constants import LIBRE_REPOS
from apothecary.subprocess.task import ProcessTask

VARIANT = "opt"


def get_bin(name: str, variant: str = VARIANT) -> Path:
    """Locate a built binary."""

    return LIBRE_REPOS.joinpath(
        "wigwam", "build", variant, "apps", f"{name}.elf"
    )


def serialize_protocols(*protos: Protocol) -> bytes:
    """Get bytes for protocol instances."""

    with BytesIO() as stream:
        for proto in protos:
            proto.write_with_id(stream)
        return stream.getvalue()


class WigwamTask(ProcessTask):
    """A task that manages a command-line invocation."""

    auto_start = False

    exec_args = [str(get_bin("wigwam"))]
