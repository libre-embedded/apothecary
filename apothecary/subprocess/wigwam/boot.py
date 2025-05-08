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
from apothecary.subprocess.enums import ProcessAction
from apothecary.subprocess.wigwam.base import WigwamTask


def abstract_socket_name(name: str) -> bytes:
    """Get bytes to use as a unix socket name."""

    fifo = ByteFifo()
    fifo.ingest(bytes(1))
    fifo.ingest(name.encode())
    result = fifo.pop(fifo.size)
    assert result
    return result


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


async def boot_wigwam(
    task: WigwamTask, queue: asyncio.Queue[bytes]
) -> asyncio.DatagramTransport:
    """Boot wigwam and connect to it."""

    cpp_rx = str(uuid.uuid4())
    cpp_tx = str(uuid.uuid4())
    task.extra_exec_args = ["unix", cpp_rx, cpp_tx]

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

    class QueueProtocol(asyncio.DatagramProtocol):
        """A simple protocol for publishing to a queue."""

        def datagram_received(self, data, _) -> None:
            """Put data in queue."""
            queue.put_nowait(data)

    # Create asyncio interface.
    (transport, _) = await asyncio.get_running_loop().create_datagram_endpoint(
        QueueProtocol, sock=sock
    )

    return transport


class WigwamInterface:
    """A class for interfacing with the wigwam runtime."""

    def __init__(
        self, queue: asyncio.Queue[bytes], transport: asyncio.DatagramTransport
    ) -> None:
        """Initialize this instance."""

        self.queue = queue
        self.transport = transport

    @staticmethod
    async def boot(task: WigwamTask) -> "WigwamInterface":
        """Boot wigwam to create a connected interface."""

        queue: asyncio.Queue[bytes] = asyncio.Queue()
        return WigwamInterface(queue, await boot_wigwam(task, queue))
