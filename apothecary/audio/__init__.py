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


def linear_normalize(
    raw: list[float], min_val: float, max_val: float
) -> list[float]:
    """Normalize values over their range."""

    val_range = max_val - min_val

    return [(x - min_val) / val_range for x in raw]


def normalized_volume_chunks(
    data: Iterable[StereoChunk], filter_depth: int = 0, normalize: bool = True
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

    if normalize:
        assert min_val is not None
        assert max_val is not None
        values = linear_normalize(values, min_val, max_val)

    if filter_depth > 1:
        avg = MovingAverage(depth=filter_depth)
        values = [avg(x) for x in values]

    return values


def normalized_volume(
    reader: WaveReader, fps: int, filter_depth: int = 0
) -> list[float]:
    """Get normalized overall-volume values per frame."""

    return normalized_volume_chunks(
        stereo_chunks(reader, fps), filter_depth=filter_depth
    )


def one_half_centered_normalize(
    raw: list[float], min_val: float, max_val: float
) -> list[float]:
    """Perform a linear normalization."""

    # calculate the range's offset from 1/2
    offset = -((min_val + max_val) / 2)

    # scale based on range
    scalar = 1.0 / (max_val - min_val)

    return [scalar * (x + offset) for x in raw]


def normalized_left_right_balance_chunks(
    data: Iterable[StereoChunk], filter_depth: int = 0, normalize: bool = True
) -> list[float]:
    """Get left/right balance scalar data from frame chunks."""

    animation_param = []
    min_val = None
    max_val = None

    for left, right in data:
        left_sum = sum(abs(x) for x in left)
        right_sum = sum(abs(x) for x in right)
        total = left_sum + right_sum

        if total == 0:
            result = 0.0
        else:
            result = (right_sum / total) - 0.5
            if min_val is None:
                min_val = result
            else:
                min_val = min(min_val, result)
            if max_val is None:
                max_val = result
            else:
                max_val = max(max_val, result)

        animation_param.append(result)

    if normalize:
        assert min_val is not None
        assert max_val is not None
        animation_param = one_half_centered_normalize(
            animation_param, min_val, max_val
        )

    if filter_depth > 1:
        avg = MovingAverage(depth=filter_depth)
        animation_param = [avg(x) for x in animation_param]

    return animation_param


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
