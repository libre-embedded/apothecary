"""
A module implementing bootstrapping interfaces to wigwam.
"""

# built-in
import asyncio
from contextlib import suppress
import socket
import uuid

# third-party
from vcorelib.io.fifo import ByteFifo

# internal
from apothecary.generated.custom.struct_receiver import RECEIVER
from apothecary.subprocess.enums import ProcessAction
from apothecary.subprocess.wigwam.base import WigwamTask


def abstract_socket_name(name: str) -> bytes:
    """Get bytes to use as a unix socket name."""

    fifo = ByteFifo()
    fifo.ingest(bytes(1))
    fifo.ingest(name.encode())
    result = fifo.pop(fifo.size)
    assert result
    return bytes(result)


def unix_socket(
    path: str | bytes,
    kind: int = socket.SOCK_DGRAM,
    proto: int = 0,
    fileno: int = None,
) -> socket.socket:
    """Create a unix socket bound to path."""

    sock = socket.socket(
        family=socket.AF_UNIX,
        type=kind | socket.SOCK_NONBLOCK,
        proto=proto,
        fileno=fileno,
    )

    sock.bind(path)

    return sock


class StructReceiverProtocol(asyncio.DatagramProtocol):
    """A simple protocol for publishing to a queue."""

    def datagram_received(self, data, _) -> None:
        """Process a message via struct receiver."""
        RECEIVER.process(data)


async def boot_wigwam(
    task: WigwamTask,
    protocol: type[asyncio.DatagramProtocol] = StructReceiverProtocol,
) -> tuple[asyncio.DatagramTransport, asyncio.DatagramProtocol]:
    """Boot wigwam and connect to it."""

    cpp_rx = str(uuid.uuid4())
    cpp_tx = str(uuid.uuid4())
    task.extra_exec_args.extend([cpp_rx, cpp_tx])

    # Create listening socket.
    sock = unix_socket(abstract_socket_name(cpp_tx))

    # Start task.
    task.actions.append(ProcessAction.START)
    assert await task.env.wait_for_enum("state", "running", 1.0)

    # Connect socket.
    aname = abstract_socket_name(cpp_rx)
    while task.running:
        with suppress(ConnectionRefusedError):
            sock.connect(aname)
            break
        await asyncio.sleep(0.1)

    # Create asyncio interface.
    return await asyncio.get_running_loop().create_datagram_endpoint(
        protocol, sock=sock
    )
