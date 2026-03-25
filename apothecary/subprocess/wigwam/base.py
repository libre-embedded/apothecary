"""
A module implementing process tasks for individual programs.
"""

# built-in
from asyncio import DatagramTransport
from pathlib import Path
from typing import cast

# third-party
from runtimepy.codec.protocol import Protocol
from runtimepy.net.arbiter.info import AppInfo, RuntimeStruct

# internal
from apothecary.libre_embedded.constants import LIBRE_REPOS
from apothecary.subprocess.task import ProcessTask
from apothecary.subprocess.wigwam.send import ProtocolSend

VARIANT = "opt"


def get_bin(name: str, variant: str = VARIANT) -> Path:
    """Locate a built binary."""

    return LIBRE_REPOS.joinpath(
        "wigwam", "build", variant, "apps", f"{name}.elf"
    )


def app_struct_forwards(
    app: AppInfo, transport: DatagramTransport, *names: str
) -> dict[str, tuple[ProtocolSend, RuntimeStruct]]:
    """Set up struct forwarding."""

    return {
        x: (
            setup_transport_forward(
                cast(RuntimeStruct, app.structs[x]).send,  # type: ignore
                transport,
            ),
            cast(RuntimeStruct, app.structs[x]),
        )
        for x in names
    }


def setup_transport_forward(
    proto: Protocol, transport: DatagramTransport, send: ProtocolSend = None
) -> ProtocolSend:
    """Set up transport forwarding."""

    if send is None:
        send = ProtocolSend(proto, transport)

    for channel in proto.names.names:
        if channel in proto.serializables:
            for instance in proto.serializables[channel]:
                setup_transport_forward(
                    cast(Protocol, instance), transport, send=send
                )
        else:
            proto.get_primitive(channel).register_callback(send.callback)

    return send


class WigwamTask(ProcessTask):
    """A task that manages a command-line invocation."""

    auto_start = False

    exec_args = ["chrt", "-f", "99", str(get_bin("wigwam"))]
