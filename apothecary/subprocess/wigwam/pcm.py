"""
A module implementing an interface for PCM audio development.
"""

# built-in
import asyncio
import io

# third-party
from runtimepy.codec.protocol import Protocol, ProtocolFactory
from runtimepy.net.arbiter import AppInfo
from runtimepy.primitives.byte_order import STD_ENDIAN, enum_registry
from runtimepy.primitives.types import Int16

# internal
from apothecary.generated.custom.struct_receiver import RECEIVER
from apothecary.subprocess.wigwam.base import WigwamTask
from apothecary.subprocess.wigwam.boot import boot_wigwam

BYTE_ORDER = STD_ENDIAN["little"]


class PcmTimestamp(ProtocolFactory):
    """No description."""

    protocol = Protocol(enum_registry(), byte_order=BYTE_ORDER)

    @classmethod
    def initialize(cls, protocol: Protocol) -> None:
        """
        Initialize this protocol.
        """

        protocol.add_field("seconds", kind="uint64")
        protocol.add_field("nanoseconds", kind="uint32")
        protocol.add_field("buffered_points", kind="uint32")


TIMESTAMP = PcmTimestamp.singleton()


def custom_message_handler(stream: io.BytesIO) -> bool:
    """Handle custom messages."""

    # Parse timestamp.
    TIMESTAMP.from_stream(stream)

    # Determine number of audio sample points.
    curr = stream.tell()
    stream.seek(0, io.SEEK_END)
    num_points = (stream.tell() - curr) // 4  # 2 * sizeof(int16)
    stream.seek(curr)

    # Parse points.
    channels: tuple[list[int], list[int]] = ([], [])
    for _ in range(num_points):
        # write to a primitive with a timestamp instead
        channels[0].append(Int16.read(stream, byte_order=BYTE_ORDER))
        # write to a primitive with a timestamp instead
        channels[1].append(Int16.read(stream, byte_order=BYTE_ORDER))

    RECEIVER.logger.info(
        "%d.%d[%d] [%d][%d]",
        TIMESTAMP["seconds"],
        TIMESTAMP["nanoseconds"],
        TIMESTAMP["buffered_points"],
        len(channels[0]),
        len(channels[1]),
    )

    return True


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    RECEIVER.add_non_struct_handler(custom_message_handler)

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]
    transport, inst = await boot_wigwam(task)

    del transport
    del inst

    while not app.stop.is_set():
        await asyncio.sleep(0.1)

    return 0
