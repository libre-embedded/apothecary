"""
A module implementing audio-related processing methods.
"""

# built-in
from typing import Iterable, Iterator

# third-party
from quasimoto.wave.reader import WaveReader
from vcorelib.math import MovingAverage

MonoChunk = list[int]
StereoChunk = tuple[MonoChunk, MonoChunk]


def stereo_chunks(reader: WaveReader, fps: int) -> Iterator[StereoChunk]:
    """Iterate over stereo chunks."""

    # assume stereo
    assert reader.channels == 2, reader.channels

    for chunk in reader.chunked_samples(reader.sample_rate // fps):
        left = []
        right = []
        for left_s, right_s in chunk:
            left.append(left_s)
            right.append(right_s)
        yield left, right


def normalized_volume_chunks(
    data: Iterable[StereoChunk], filter_depth: int = 0
) -> list[float]:
    """Get normalized overall-volume values per frame."""

    values = []
    min_val = None
    max_val = None

    for left, right in data:
        val = (sum(abs(x) for x in left) + sum(abs(x) for x in right)) / 2.0

        if min_val is None:
            min_val = val
        else:
            min_val = min(min_val, val)

        if max_val is None:
            max_val = val
        else:
            max_val = max(max_val, val)

        values.append(val)

    assert min_val is not None
    assert max_val is not None
    val_range = max_val - min_val

    normalized = [(x - min_val) / val_range for x in values]

    if filter_depth > 1:
        avg = MovingAverage(depth=filter_depth)
        normalized = [avg(x) for x in normalized]

    return normalized


def normalized_volume(
    reader: WaveReader, fps: int, filter_depth: int = 0
) -> list[float]:
    """Get normalized overall-volume values per frame."""

    return normalized_volume_chunks(
        stereo_chunks(reader, fps), filter_depth=filter_depth
    )


def normalized_left_right_balance_chunks(
    data: Iterable[StereoChunk], filter_depth: int = 0
) -> list[float]:
    """Get left/right balance scalar data from frame chunks."""

    animation_param = []
    min_val = 0.0
    max_val = 0.0

    for left, right in data:
        left_sum = sum(abs(x) for x in left)
        right_sum = sum(abs(x) for x in right)

        if left_sum == 0 and right_sum == 0:
            result = 0.0
        else:
            result = (right_sum / (left_sum + right_sum)) - 0.5
            min_val = min(min_val, result)
            max_val = max(max_val, result)

        animation_param.append(result)

    offset = -((min_val + max_val) / 2)
    scalar = 1.0 / (max_val - min_val)

    normalized = [scalar * (x + offset) for x in animation_param]

    if filter_depth > 1:
        avg = MovingAverage(depth=filter_depth)
        normalized = [avg(x) for x in normalized]

    return normalized


def normalized_left_right_balance(  # pylint: disable=too-many-locals
    reader: WaveReader, fps: int, filter_depth: int = 0
) -> list[float]:
    """
    Get an animation parameter (domain -0.5 to 0.5) based on L/R balance of
    audio. Creates one parameter per video frame. Can also apply an averaging
    filter.
    """

    return normalized_left_right_balance_chunks(
        stereo_chunks(reader, fps), filter_depth=filter_depth
    )
