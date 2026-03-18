"""
A module implementing an interface for PCM audio development.
"""

# built-in
import asyncio
import io

from runtimepy.codec.protocol.receiver import NonStructHandler

# third-party
from runtimepy.net.arbiter import AppInfo
from vcorelib.math.constants import to_nanos

# internal
from apothecary.generated.custom.struct_receiver import RECEIVER
from apothecary.generated.enums.sample_rate import SampleRate
from apothecary.generated.structs.audio import Audio
from apothecary.generated.structs.pcm_control import PcmControl
from apothecary.generated.structs.pcm_status import PcmStatus
from apothecary.subprocess.wigwam.base import WigwamTask, serialize_protocols
from apothecary.subprocess.wigwam.boot import boot_wigwam
from apothecary.util import PROC, aread_str


def create_custom_message_handler() -> NonStructHandler:
    """Create audio sample data handler."""

    timestamp = PcmStatus.singleton()
    stereo = Audio.singleton()
    sample_rate = SampleRate.default()
    assert sample_rate is not None
    sample_dt = to_nanos(1 / sample_rate.value)

    def custom_message_handler(stream: io.BytesIO) -> bool:
        """Handle custom messages."""

        # Parse timestamp.
        timestamp.from_stream(stream)

        # Compute nanosecond timestamp for this segment.
        # pylint: disable=unsubscriptable-object
        timestamp_ns = (
            to_nanos(int(timestamp["seconds"]))
            + int(timestamp["nanoseconds"])
            + to_nanos(int(timestamp["buffered_points"]) / sample_rate.value)
        )
        # pylint: enable=unsubscriptable-object

        # Determine number of audio sample points.
        curr = stream.tell()
        stream.seek(0, io.SEEK_END)
        num_points = (stream.tell() - curr) // 4  # 2 * sizeof(int16)
        stream.seek(curr)

        # Parse points.
        for _ in range(num_points):
            stereo.from_stream(stream, timestamp_ns=timestamp_ns)
            timestamp_ns += sample_dt

        return True

    return custom_message_handler


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    RECEIVER.add_non_struct_handler(create_custom_message_handler())

    # Squelches log.
    RECEIVER.add_handler(PcmControl.id())

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]

    # Find sound card index number.
    contents = {}
    for line in (
        await aread_str(
            PROC.joinpath("asound", str(task.config["card"]), "pcm0p", "info")
        )
    ).split("\n")[:-1]:
        key, val = line.split(":")
        contents[key] = val

    task.extra_exec_args.append(f"hw:{contents['card']},0")

    transport, _ = await boot_wigwam(task)

    ctl_inst = app.structs["pcm_control"].send  # type: ignore

    def forward_ctl_callback(_: float, __: float) -> None:
        """Send structure via unix socket."""
        transport.sendto(serialize_protocols(ctl_inst))

    for channel in ctl_inst.names.names:
        ctl_inst.get_primitive(channel).register_callback(forward_ctl_callback)

    idx = 0
    while not app.stop.is_set():
        await asyncio.sleep(0.12)

        if idx > 0 and idx % 60 == 0:
            app.logger.info("mark=%d", idx)
            # with io.BytesIO() as stream:
            #     stream.write(RECEIVER.non_struct_message_prefix)
            #     stream.write(f"hello, world! (apothecary) {idx}".encode())
            #     transport.sendto(stream.getvalue())

        idx += 1

    return 0
