"""
A module implementing unix socket communication interfaces.
"""

# built-in
import asyncio
from io import BytesIO
from random import randbytes
from typing import cast

# third-party
from runtimepy.codec.protocol import Protocol
from runtimepy.net.arbiter import AppInfo
from vcorelib.io import BinaryMessage
from vcorelib.logging import LoggerMixin
from vcorelib.math import TIMER, MovingAverage, RateLimiter, nano_str

# internal
from apothecary.generated.custom.struct_receiver import RECEIVER
from apothecary.generated.structs.cobs_decoder import CobsDecoder
from apothecary.generated.structs.cobs_encoder import CobsEncoder
from apothecary.generated.structs.struct1 import Struct1
from apothecary.generated.structs.struct2 import Struct2
from apothecary.subprocess.wigwam.base import WigwamTask
from apothecary.subprocess.wigwam.boot import boot_wigwam


def print_protocol_handler(proto: Protocol) -> None:
    """Print information about this protocol."""

    print(proto)


def custom_message_handler(stream: BytesIO) -> bool:
    """Handle custom messages."""

    RECEIVER.logger.info("custom message: %s", stream.read())
    return True


def serialize_protocols(*protos: Protocol) -> bytes:
    """Get bytes for protocol instances."""

    with BytesIO() as stream:
        for proto in protos:
            proto.write_with_id(stream)
        return stream.getvalue()


class QueueProtocol(asyncio.DatagramProtocol):
    """A simple protocol for publishing to a queue."""

    queue: asyncio.Queue[BinaryMessage]

    def datagram_received(self, data, _) -> None:
        """Process a message via struct receiver."""
        self.queue.put_nowait(data)


async def serial_loopback(app: AppInfo) -> int:
    """A developmental application."""

    tasks = list(app.search_tasks(WigwamTask))
    assert len(tasks) == 2

    main, inst = await boot_wigwam(tasks[0], protocol=QueueProtocol)
    queue: asyncio.Queue[BinaryMessage] = asyncio.Queue()
    inst.queue = queue  # type: ignore

    class EchoProtocol(asyncio.DatagramProtocol):
        """A simple protocol for publishing to a queue."""

        transport: asyncio.DatagramTransport

        def datagram_received(self, data, _) -> None:
            """Process a message via struct receiver."""
            self.transport.sendto(data)

    transport, inst = await boot_wigwam(tasks[1], protocol=EchoProtocol)
    inst.transport = transport  # type: ignore

    # use control struct to set tx interval, msg size (use random bytes)
    # etc., measure round-trip loopback latency etc
    log = LoggerMixin()
    limiter = RateLimiter.from_s(1)
    period_s = 0.01
    latency = MovingAverage(depth=int(1 / period_s))
    payload_size = 256

    idx = 0
    while not app.stop.is_set():
        msg = randbytes(payload_size)
        main.sendto(msg)
        result = None
        with TIMER.measure_ns() as token:
            try:
                result = await asyncio.wait_for(queue.get(), timeout=period_s)
                queue.task_done()
            except TimeoutError:
                pass

        if result:
            if result != msg:
                app.logger.error(
                    "Data mismatch! msg[%d] != result[%d]",
                    len(msg),
                    len(result),
                )
            else:
                log.governed_log(
                    limiter,
                    "%ss (round-trip latency)",
                    nano_str(int(latency(TIMER.result(token))), is_time=True),
                )
        else:
            log.governed_log(limiter, "timed out")

        await asyncio.sleep(period_s)
        idx += 1

    return 0


def null_protocol_handler(_: Protocol) -> None:
    """Does nothing."""


async def serial_telemetry(app: AppInfo) -> int:
    """A developmental application."""

    RECEIVER.add_non_struct_handler(custom_message_handler)
    for kind in [CobsDecoder, CobsEncoder]:
        RECEIVER.add_handler(kind.id(), null_protocol_handler)

    transports = []
    tasks = list(app.search_tasks(WigwamTask))
    for task in tasks:
        transports.append(await boot_wigwam(task))

    idx = 0
    while not app.stop.is_set() and all(x.running for x in tasks):
        for transport in transports:
            with BytesIO() as stream:
                stream.write(RECEIVER.non_struct_message_prefix)
                stream.write(f"Hello, world! {idx}".encode())
                transport[0].sendto(stream.getvalue())

        await asyncio.sleep(1.0)
        idx += 1

    return 0


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    # Add receive handlers.
    RECEIVER.add_non_struct_handler(custom_message_handler)
    RECEIVER.add_handler(Struct1.id(), print_protocol_handler)
    RECEIVER.add_handler(Struct2.id(), print_protocol_handler)

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]
    transport, _ = await boot_wigwam(task)

    struct1 = Struct1.instance()
    struct1["field1"] = 5
    struct1["field2"] = "c"
    struct1["field3"] = "d"
    struct1["field4"] = -5

    struct2 = Struct2.instance()
    struct2["field6"] = "c"
    struct2["field7"] = "d"

    # Wait for process to exit.
    idx = 0
    while task.running:
        struct1["field1"] = cast(int, struct1["field1"]) + 1
        struct1["field4"] = cast(int, struct1["field4"]) - 1
        struct2["field5"] = cast(int, struct2["field5"]) + 1
        struct2["field8"] = cast(int, struct2["field8"]) - 1

        transport.sendto(serialize_protocols(struct1, struct2))

        with BytesIO() as stream:
            stream.write(RECEIVER.non_struct_message_prefix)
            stream.write(f"hello, world! (apothecary) {idx}".encode())
            transport.sendto(stream.getvalue())

        await asyncio.sleep(1.0)
        idx += 1

    return 0
