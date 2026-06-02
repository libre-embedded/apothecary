"""
A module implementing audio-related processing methods.
"""

# built-in
from typing import Iterable, Iterator

# third-party
from quasimoto.wave.reader import WaveReader

# internal
from apothecary.math import symmetric_average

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


def linear_normalize(raw: list[float]) -> list[float]:
    """Normalize values over their range."""

    min_val = min(raw)
    max_val = max(raw)
    val_range = max_val - min_val
    return [(x - min_val) / val_range for x in raw]


def normalized_volume_chunks(
    data: Iterable[StereoChunk], filter_depth: int = 0, normalize: bool = True
) -> list[float]:
    """Get normalized overall-volume values per frame."""

    values = []

    for left, right in data:
        values.append(
            (sum(abs(x) for x in left) + sum(abs(x) for x in right)) / 2.0
        )

    if filter_depth > 1:
        # avg = MovingAverage(depth=filter_depth)
        # values = [avg(x) for x in values]
        values = symmetric_average(filter_depth, values)

    if normalize:
        values = linear_normalize(values)

    return values


def normalized_volume(
    reader: WaveReader, fps: int, filter_depth: int = 0
) -> list[float]:
    """Get normalized overall-volume values per frame."""

    return normalized_volume_chunks(
        stereo_chunks(reader, fps), filter_depth=filter_depth
    )


def one_half_centered_normalize(raw: list[float]) -> list[float]:
    """Perform a linear normalization."""

    min_val = min(raw)
    max_val = max(raw)

    # calculate the range's offset from 1/2
    offset = -((min_val + max_val) / 2)

    # scale based on range
    scalar = 1.0 / (max_val - min_val)

    return [scalar * (x + offset) for x in raw]


def normalized_left_right_balance_chunks(  # pylint: disable=too-many-locals
    data: Iterable[StereoChunk],
    filter_depth: int = 0,
    normalize: bool = True,
    center: bool = True,
) -> list[float]:
    """Get left/right balance scalar data from frame chunks."""

    animation_param = []

    left_sums = []
    right_sums = []
    for left, right in data:
        left_sums.append(sum(abs(x) for x in left))
        right_sums.append(sum(abs(x) for x in right))

    max_total = max(x + y for x, y in zip(left_sums, right_sums))

    scalars = []
    for left_sum, right_sum in zip(left_sums, right_sums):
        total = left_sum + right_sum

        if total == 0:
            result = 0.0
            scalars.append(0.0)
        else:
            result = (right_sum / total) - 0.5
            scalars.append(total / max_total)

        animation_param.append(result)

    if filter_depth > 1:
        # avg = MovingAverage(depth=filter_depth)
        # animation_param = [avg(x) for x in animation_param]
        animation_param = symmetric_average(filter_depth, animation_param)

    if normalize:
        animation_param = one_half_centered_normalize(animation_param)

    if center:
        mean = sum(animation_param) / len(animation_param)

        # ratio of desired max to new max
        positive_scalar = 0.5 / (0.5 - mean)
        negative_scalar = -0.5 / (-0.5 - mean)

        final = []
        for point in [x - mean for x in animation_param]:
            if point > 0:
                final.append(positive_scalar * point)
            elif point < 0:
                final.append(negative_scalar * point)
            else:
                final.append(point)

        animation_param = final

    # Apply weights last.
    return [x * y for x, y in zip(animation_param, scalars)]


def normalized_left_right_balance(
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
