"""
A module implementing process tasks for individual programs.
"""

# built-in
from asyncio import DatagramTransport
from io import BytesIO
from pathlib import Path
from typing import Callable

# third-party
from runtimepy.codec.protocol import Protocol
from runtimepy.net.arbiter import AppInfo

# internal
from apothecary.libre_embedded.constants import LIBRE_REPOS
from apothecary.subprocess.task import ProcessTask

VARIANT = "opt"


def get_bin(name: str, variant: str = VARIANT) -> Path:
    """Locate a built binary."""

    return LIBRE_REPOS.joinpath(
        "wigwam", "build", variant, "apps", f"{name}.elf"
    )


def app_struct_forwards(
    app: AppInfo, transport: DatagramTransport, *names: str
) -> None:
    """Set up struct forwarding."""

    for name in names:
        setup_transport_forward(
            app.structs[name].send,  # type: ignore
            transport,
        )


def setup_transport_forward(
    proto: Protocol,
    transport: DatagramTransport,
    callback: Callable[[float, float], None] = None,
) -> None:
    """Set up transport forwarding."""

    def forward_ctl_callback(_: float, __: float) -> None:
        """Send structure via unix socket."""
        transport.sendto(serialize_protocols(proto))

    if callback is None:
        callback = forward_ctl_callback

    for channel in proto.names.names:
        if channel in proto.serializables:
            for instance in proto.serializables[channel]:
                setup_transport_forward(
                    instance, transport, callback=callback  # type: ignore
                )
        else:
            proto.get_primitive(channel).register_callback(callback)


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
