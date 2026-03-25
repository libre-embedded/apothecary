"""
A module implementing an interface for PCM audio development.
"""

# built-in
import asyncio
import io
from typing import Optional

# third-party
import numpy as np
from runtimepy.channel.environment.base import ChannelValue
from runtimepy.codec.protocol.base import ProtocolPrimitive
from runtimepy.codec.protocol.receiver import NonStructHandler
from runtimepy.net.arbiter.info import AppInfo, RuntimeStruct
from runtimepy.primitives.int import SignedInt
from scipy.fft import rfft, rfftfreq
from vcorelib.io.bus import BUS
from vcorelib.math.constants import to_nanos

# internal
from apothecary.generated.custom.struct_receiver import RECEIVER
from apothecary.generated.enums.frame_rate import FrameRate
from apothecary.generated.enums.sample_rate import SampleRate
from apothecary.generated.enums.wave_shape import WaveShape
from apothecary.generated.structs.audio import Audio
from apothecary.generated.structs.pcm_control import PcmControl
from apothecary.generated.structs.pcm_status import PcmStatus
from apothecary.subprocess.wigwam.base import (
    WigwamTask,
    app_struct_forwards,
)
from apothecary.subprocess.wigwam.boot import boot_wigwam
from apothecary.subprocess.wigwam.send import ProtocolSend
from apothecary.util import parse_proc_file, proc_path_exists

IntSampleBuffer = np.typing.NDArray[np.int_]
FftResult = tuple[
    np.typing.NDArray[np.float64], list[np.typing.NDArray[np.float64]]
]


class PrimitiveSampler:
    """A class implementing an interface for runtime FFT computation."""

    def __init__(
        self, primitives: list[SignedInt], batch_size: int, sample_rate: int
    ) -> None:
        """Initialize this instance."""

        self.primitives = primitives
        assert len(self.primitives)
        self.batch_size = batch_size
        self.hanning = np.hanning(self.batch_size)
        self.frequencies = rfftfreq(self.batch_size, 1 / sample_rate)

        bounds = self.primitives[0].kind.int_bounds
        assert bounds is not None
        self.normal_divisor = float(bounds.max + 1)

        self.index: int = 0
        self.channels: list[IntSampleBuffer] = [
            np.zeros(self.batch_size, dtype=int)
            for _ in range(len(self.primitives))
        ]

    @property
    def chunk_size(self) -> int:
        """Determine the size of audio sample chunks in bytes."""

        return len(self.primitives) * self.primitives[0].kind.size

    def sample(self) -> Optional[FftResult]:
        """Collect a sample."""

        result = None

        for chan, prim in enumerate(self.primitives):
            self.channels[chan][self.index] = prim.raw.value
        self.index += 1

        # Forward (normalized) sample batch.
        if self.index == self.batch_size:
            result = (
                self.frequencies,
                [
                    rfft(  # pylint: disable=no-member
                        (x.astype(np.float64) / self.normal_divisor)
                        * self.hanning,
                        overwrite_x=True,
                    ).real
                    for x in self.channels
                ],
            )
            self.index = 0

        return result


def create_custom_message_handler(
    queue: asyncio.Queue[FftResult],
    sample_rate: SampleRate,
    frame_rate: FrameRate,
) -> NonStructHandler:
    """Create audio sample data handler."""

    timestamp = PcmStatus.singleton()
    audio = Audio.singleton()
    assert sample_rate is not None
    sample_dt = to_nanos(1 / sample_rate.value)

    sampler = PrimitiveSampler(
        # pylint: disable=protected-access
        audio._regular_fields["sample"],  # type: ignore
        # pylint: enable=protected-access
        sample_rate.value // frame_rate.value,
        sample_rate.value,
    )
    chunk_size = sampler.chunk_size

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
        num_points = (stream.tell() - curr) // chunk_size
        stream.seek(curr)

        # Parse points.
        for _ in range(num_points):
            audio.from_stream(stream, timestamp_ns=timestamp_ns)
            timestamp_ns += sample_dt

            result = sampler.sample()
            if result:
                queue.put_nowait(result)

        return True

    return custom_message_handler


async def music(
    send: ProtocolSend, struct: RuntimeStruct, stop: asyncio.Event
) -> None:
    """Create sound via 'pcm_control' structure."""

    one_beat = 0.5

    sequence: list[tuple[dict[str, ProtocolPrimitive], float]] = [
        ({"channel.0.enable": True, "channel.1.enable": True}, one_beat),
        ({"channel.0.enable": False, "channel.1.enable": False}, one_beat),
    ]

    try:
        while not stop.is_set():
            for item in sequence:
                with send.context():
                    for name, value in item[0].items():
                        struct.env[f"tx.{name}"] = value
                await asyncio.sleep(item[1])
    except KeyError as exc:
        struct.logger.exception(exc)
        stop.set()


class SequenceSender:
    """A class capable of sending struct sequences."""

    def __init__(
        self,
        send: ProtocolSend,
        struct: RuntimeStruct,
        init: dict[str, ChannelValue] = None,
    ) -> None:
        """Initialize this instance."""

        self.send = send
        self.struct = struct

        if init:
            self.update(init)

    def update(self, data: dict[str, ChannelValue]) -> None:
        """Set values from a dictionary."""

        with self.send.context(send=False):
            for key, value in data.items():
                self[key] = value

    def sequence(self, *datas: dict[str, ChannelValue]) -> None:
        """Send a sequence of struct instances."""

        with io.BytesIO() as stream:
            for data in datas:
                self.update(data)
                self.send.proto.write_with_id(stream)
            self.send.transport.sendto(stream.getvalue())

    def __setitem__(self, key: str, value: ChannelValue) -> None:
        """Set a channel value."""
        self.struct.env[f"tx.{key}"] = value


async def music_phonon(
    send: ProtocolSend, struct: RuntimeStruct, stop: asyncio.Event
) -> None:
    """Create sound via phonons."""

    main_freq = 432.0 / 2.0

    base_duration = 0.125

    sequence = SequenceSender(
        send,
        struct,
        init={
            "gain_db": -20.0,
            "duration": base_duration,
            "frequency": main_freq,
            # TRIANGLE, SQUARE, SAWTOOTH
            "shape": WaveShape.default(),
        },
    )

    ratios = [
        1 / 1,
        9 / 8,
        5 / 4,
        4 / 3,
        3 / 2,
        5 / 3,
        7 / 4,  # blue note?
        15 / 8,
        2 / 1,
    ]

    while not stop.is_set():

        sequence.sequence({"frequency": main_freq * ratios[0]})
        if not stop.is_set():
            await asyncio.sleep(base_duration)

        for ratio in ratios[1:-1]:
            sequence.sequence({"frequency": main_freq * ratio})
            if not stop.is_set():
                await asyncio.sleep(base_duration)

        sequence.sequence({"frequency": main_freq * ratios[-1]})
        if not stop.is_set():
            await asyncio.sleep(base_duration)

        for ratio in reversed(ratios[1:-1]):
            sequence.sequence({"frequency": main_freq * ratio})
            if not stop.is_set():
                await asyncio.sleep(base_duration)

        # could make main_freq random
        # main_freq *= 1 + (1 / 12)


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    queue: asyncio.Queue[FftResult] = asyncio.Queue()
    RECEIVER.add_non_struct_handler(
        create_custom_message_handler(
            queue, SampleRate.default(), FrameRate.default()
        )
    )

    # Squelches log.
    RECEIVER.add_handler(PcmControl.id())

    # Boot wigwam.
    task = list(app.search_tasks(WigwamTask))[0]

    # Fallback to HDMI interface.
    card = "IQaudIODAC"
    if not proc_path_exists("asound", card):
        card = str(task.config.get("card", "vc4hdmi0"))
    contents = await parse_proc_file("asound", card, "pcm0p", "info")
    task.extra_exec_args.append(
        f"{'plug' if 'hdmi' in card else ''}hw:{contents['card']},0"
    )

    transport, _ = await boot_wigwam(task)

    name = "phonon"
    send, struct = app_struct_forwards(app, transport, name, "pcm_control")[
        name
    ]
    music_task = asyncio.create_task(music_phonon(send, struct, app.stop))

    while not app.stop.is_set():
        try:
            result = await asyncio.wait_for(queue.get(), timeout=0.1)
            await BUS.send_ro(
                "ui_fft", {"axis": result[0], "data": result[1]}, null_ok=True
            )
        except TimeoutError:
            pass

    await music_task

    return 0
