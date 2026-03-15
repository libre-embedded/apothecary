"""
A module implementing an interface for PCM audio development.
"""

# built-in
import asyncio
import io

# third-party
from runtimepy.net.arbiter import AppInfo
from runtimepy.primitives.byte_order import STD_ENDIAN
from vcorelib.math.constants import to_nanos

# internal
from apothecary.generated.custom.struct_receiver import RECEIVER
from apothecary.generated.structs.pcm_control import PcmControl
from apothecary.generated.structs.pcm_status import PcmStatus
from apothecary.generated.structs.stereo import Stereo
from apothecary.subprocess.wigwam.base import WigwamTask, serialize_protocols
from apothecary.subprocess.wigwam.boot import boot_wigwam

BYTE_ORDER = STD_ENDIAN["little"]


TIMESTAMP = PcmStatus.singleton()
STEREO = Stereo.singleton()
SAMPLE_RATE = 48000
SAMPLE_DT = to_nanos(1 / SAMPLE_RATE)


def custom_message_handler(stream: io.BytesIO) -> bool:
    """Handle custom messages."""

    # Parse timestamp.
    TIMESTAMP.from_stream(stream)

    # Compute nanosecond timestamp for this segment.
    # pylint: disable=unsubscriptable-object
    timestamp_ns = (
        to_nanos(int(TIMESTAMP["seconds"]))
        + int(TIMESTAMP["nanoseconds"])
        + to_nanos(int(TIMESTAMP["buffered_points"]) / SAMPLE_RATE)
    )
    # pylint: enable=unsubscriptable-object

    # Determine number of audio sample points.
    curr = stream.tell()
    stream.seek(0, io.SEEK_END)
    num_points = (stream.tell() - curr) // 4  # 2 * sizeof(int16)
    stream.seek(curr)

    # Parse points.
    for _ in range(num_points):
        STEREO.from_stream(stream, timestamp_ns=timestamp_ns)
        timestamp_ns += SAMPLE_DT

    return True


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    RECEIVER.add_non_struct_handler(custom_message_handler)

    # Squelches log.
    RECEIVER.add_handler(PcmControl.id())

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]
    transport, _ = await boot_wigwam(task)

    ctl_inst = app.structs["pcm_control"].send  # type: ignore

    def forward_ctl_callback(_: float, __: float) -> None:
        """Send structure via unix socket."""
        transport.sendto(serialize_protocols(ctl_inst))

    ctl_inst.get_primitive("frequency").register_callback(forward_ctl_callback)

    idx = 0
    while not app.stop.is_set():
        await asyncio.sleep(0.12)

        if idx > 0 and idx % 60 == 0:
            with io.BytesIO() as stream:
                stream.write(RECEIVER.non_struct_message_prefix)
                stream.write(f"hello, world! (apothecary) {idx}".encode())
                transport.sendto(stream.getvalue())

        idx += 1

    return 0
