"""
A module implementing digital signal processing interfaces.
"""

# built-in
from typing import cast

# third-party
from quasimoto.sampler.frequency import HasFrequencyMixin
from runtimepy.net.arbiter import AppInfo
from runtimepy.net.arbiter.info import RuntimeStruct
from runtimepy.primitives import Bool, Double
from vcorelib.math import default_time_ns, from_nanos


def symmetric_average(depth: int, samples: list[int | float]) -> list[float]:
    """Perform symmetric rolling averaging of samples."""

    look_depth = (depth - 1) / 2
    fractional = look_depth % 1
    look_depth = int(look_depth - fractional)

    result = []
    num_samples = len(samples)

    for idx, sample in enumerate(samples):
        current = sample

        # Look ahead and behind.
        for look_idx in range(look_depth):
            abs_idx = idx + (1 + look_idx)
            current += samples[abs_idx % num_samples]

            abs_idx = idx - (1 + look_idx)
            while abs_idx < 0:
                abs_idx += num_samples
            current += samples[abs_idx % num_samples]

        if fractional:
            abs_idx = idx + (1 + look_depth)
            current += fractional * samples[abs_idx % num_samples]
            abs_idx = idx - (1 + look_depth)
            while abs_idx < 0:
                abs_idx += num_samples
            current += fractional * samples[abs_idx % num_samples]

        result.append(current / depth)

    return result


class SignalSimulation(RuntimeStruct):
    """A sample signal for testing digital filters."""

    signal: Double
    filtered: Double
    source: HasFrequencyMixin
    times: list[int]
    next_shape: Bool

    def init_env(self) -> None:
        """Initialize this struct's environment."""

        self.signal = Double()
        self.filtered = Double()
        self.source = HasFrequencyMixin()
        self.env.int_channel("window", default=800, commandable=True)
        self.env.int_channel(
            "filter_depth", "uint8", default=200, commandable=True
        )
        self.env.channel("value", self.signal)
        self.env.channel("filtered", self.filtered)
        self.env.channel("frequnecy", self.source.frequency, commandable=True)
        self.times = []
        self.next_shape = Bool()
        self.env.channel("next_shape", self.next_shape, commandable=True)

        def do_next_shape(_: bool, __: bool) -> None:
            """Poll every step edge."""
            self.source.next_shape()

        self.next_shape.register_callback(do_next_shape)

    def poll(self) -> None:
        """Poll all other entities."""

        self.times.append(default_time_ns())

        if len(self.times) >= self.env.value("window"):  # type: ignore
            # Original signal.
            batch = []
            for time_ns in self.times:
                current = self.source.by_shape[
                    cast(int, self.source.shape.value)
                ](from_nanos(time_ns))
                batch.append(current)
                self.signal.set_value(current, timestamp_ns=time_ns)

            # Filtered signal.
            filtered = symmetric_average(
                cast(int, self.env.value("filter_depth")), batch
            )
            for current, time_ns in zip(filtered, self.times):
                self.filtered.set_value(current, timestamp_ns=time_ns)

            self.times = []


async def symmetric_average_test(app: AppInfo) -> int:
    """Test the symmetric average method."""

    await app.stop.wait()

    return 0
