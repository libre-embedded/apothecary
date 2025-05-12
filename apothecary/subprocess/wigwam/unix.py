"""
A module implementing unix socket communication interfaces.
"""

# built-in
import asyncio
from io import BytesIO
from typing import cast

# third-party
from runtimepy.codec.protocol import Protocol
from runtimepy.net.arbiter import AppInfo

# internal
from apothecary.generated.custom.struct_receiver import RECEIVER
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


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    # Add receive handlers.
    RECEIVER.add_non_struct_handler(custom_message_handler)
    RECEIVER.add_handler(Struct1.id(), print_protocol_handler)
    RECEIVER.add_handler(Struct2.id(), print_protocol_handler)

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]
    transport = await boot_wigwam(task)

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
