"""
A module implementing unix socket communication interfaces.
"""

# built-in
from argparse import Namespace
import asyncio
from io import BytesIO
from os import linesep
from random import randbytes
from typing import Optional, cast

# third-party
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.codec.protocol import Protocol
from runtimepy.net.arbiter.info import AppInfo, RuntimeStruct
from vcorelib.dict import GenericStrDict
from vcorelib.io import BinaryMessage
from vcorelib.io.bus import BUS
from vcorelib.logging import LoggerMixin
from vcorelib.math import (
    TIMER,
    MovingAverage,
    RateLimiter,
    RateTracker,
    nano_str,
)

# internal
from apothecary.generated.custom.struct_receiver import RECEIVER
from apothecary.generated.structs.actionable import Actionable
from apothecary.generated.structs.rgb_demo import RgbDemo
from apothecary.generated.structs.struct1 import Struct1
from apothecary.generated.structs.struct2 import Struct2
from apothecary.subprocess.wigwam.base import WigwamTask, app_struct_forwards
from apothecary.subprocess.wigwam.boot import boot_wigwam
from apothecary.subprocess.wigwam.send import serialize_protocols
from apothecary.util import exec_payload


def print_protocol_handler(proto: Protocol) -> None:
    """Print information about this protocol."""

    print(proto)


def custom_message_handler(stream: BytesIO) -> bool:
    """Handle custom messages."""

    RECEIVER.logger.info("custom message: %s", stream.read())
    return True


class QueueProtocol(asyncio.DatagramProtocol):
    """A simple protocol for publishing to a queue."""

    queue: asyncio.Queue[BinaryMessage]

    def datagram_received(self, data, _) -> None:
        """Process a message via struct receiver."""
        self.queue.put_nowait(data)


async def echo_test_echoer(app: AppInfo) -> int:
    """A developmental application."""

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]
    transport, _ = await boot_wigwam(task)

    def echo_handler(stream: BytesIO) -> bool:
        """Handle custom messages."""

        with BytesIO() as out_stream:
            out_stream.write(RECEIVER.non_struct_message_prefix)
            out_stream.write(stream.read())
            transport.sendto(out_stream.getvalue())

        return True

    RECEIVER.add_non_struct_handler(echo_handler)

    while not app.stop.is_set() and task.running:
        await asyncio.sleep(0.1)

    return 0


class FeedbackStructSender:
    """
    A class implementing an interface for pacing struct-message sends based
    on received feedback messages.
    """

    def __init__(self, identifier: int, struct: RuntimeStruct) -> None:
        """Initialize this instance."""

        self.logger = struct.logger
        assert struct.send is not None and struct.recv is not None
        self.send_struct = struct.send
        self.queue: asyncio.Queue[bytes] = asyncio.Queue()

        def struct_handler(recv: Protocol) -> None:
            """Takes no action."""
            self.queue.put_nowait(serialize_protocols(recv))

        RECEIVER.add_handler(identifier, struct_handler)

    async def send(
        self, transport: asyncio.DatagramTransport, timeout: float
    ) -> bool:
        """Send a struct instance and wait for feedback."""

        result = False

        raw = serialize_protocols(self.send_struct)
        transport.sendto(raw)
        try:
            recv = await asyncio.wait_for(self.queue.get(), timeout)
            result = raw == recv
            if not result:
                self.logger.warning("Feedback did not match command.")
        except TimeoutError:
            self.logger.warning("Command timed-out after %fs.", timeout)

        return result


async def echo_test_driver(  # pylint: disable=too-many-locals
    app: AppInfo,
) -> int:
    """A developmental application."""

    def log_custom_message(stream: BytesIO) -> bool:
        """Handle custom messages."""
        task.logger.info(stream.read().decode().rstrip())
        return True

    # Log custom messages.
    RECEIVER.add_non_struct_handler(log_custom_message)

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]
    transport, _ = await boot_wigwam(task)

    def send_cmd(data: str) -> None:
        """Send a string command."""
        app.logger.info("Sending command string '%s'.", data)
        with BytesIO() as stream:
            stream.write(RECEIVER.non_struct_message_prefix)
            stream.write((data + linesep).encode())
            transport.sendto(stream.getvalue())

    async def cli(args: Namespace, _: Optional[FieldOrChannel]) -> None:
        """Send a string message."""
        send_cmd(" ".join(args.extra))

    task.command.register_custom_commands(cli)

    async def bus_handler(payload: GenericStrDict) -> None:
        """Handle a bus message."""

        if "cli" in payload:
            send_cmd(" ".join(payload["cli"]))

        if "exec" in payload:
            await exec_payload(payload["exec"], {}, logger=task.logger)

    BUS.register_ro(task.name, bus_handler)

    sender = FeedbackStructSender(
        RgbDemo.id(), cast(RuntimeStruct, app.structs["rgb_demo"])
    )

    app_struct_forwards(app, transport, "actionable")
    RECEIVER.add_handler(Actionable.id())

    # run cmd forward / feedback pacer main loop

    rgb_demo = app.structs["rgb_demo"]
    leds = rgb_demo.send.serializables["leds"]  # type: ignore

    curr = 0
    incr = 1
    rate = RateTracker()
    average = MovingAverage()
    max_rate = 0.0
    color = "red"
    while not app.stop.is_set() and task.running:
        for idx in range(16):
            leds[idx][color] = curr

        if await sender.send(transport, 0.25):
            new_rate = average(rate())
            if new_rate > max_rate:
                max_rate = new_rate
                app.logger.info("max rate detected: %f", max_rate)

            curr += incr
            if curr in (0, 32):
                app.logger.info("%f", new_rate)
                incr *= -1

                if incr == 1:
                    if color == "red":
                        color = "blue"
                    elif color == "blue":
                        color = "green"
                    elif color == "green":
                        color = "red"

    return 0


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

        await asyncio.sleep(0.1)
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
