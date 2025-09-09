"""
A module implementing audio processing interfaces.
"""

# built-in
from contextlib import AsyncExitStack
from pathlib import Path

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.math import MovingAverage

# internal
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config
from apothecary.video import video_writer

# new method to generate audio, stereo pan etc stuff, then generate animated
# video from it + use ffmpeg to combine audio and video to one ==
# full pipeline to source creation for final OBS product


# pylint: disable=too-many-locals
async def dev(app: AppInfo) -> int:
    """A developmental application."""

    variant = app.config_param("variant", "__root__")
    config = SvgenConfig(project=app.config_param("project", "guild"))

    animation_param = []
    min_val = 0.0
    max_val = 0.0
    fps = app.config_param("fps", 60)

    async with AsyncExitStack() as stack:
        writer = await stack.enter_async_context(
            video_writer(Path("test"), app.logger)
        )

        reader: WaveReader = stack.enter_context(
            WaveReader.from_path(Path(app.config_param("wav", "")))
        )
        # assume stereo
        assert reader.channels == 2, reader.channels

        for chunk in reader.chunked_samples(reader.sample_rate // fps):
            left = []
            right = []
            for left_s, right_s in chunk:
                left.append(left_s)
                right.append(right_s)

            left_sum = sum(abs(x) for x in left)
            right_sum = sum(abs(x) for x in right)

            result = (left_sum / (left_sum + right_sum)) - 0.5
            animation_param.append(result)

            min_val = min(min_val, result)
            max_val = max(max_val, result)

        offset = -((min_val + max_val) / 2)
        scalar = 1.0 / (max_val - min_val)
        print(f"offset: {offset}, scalar: {scalar}")

        # run through a quarter second rolling average
        avg = MovingAverage(depth=15)
        normalized = [
            avg(x) for x in [scalar * (x + offset) for x in animation_param]
        ]
        frame_offset = len(normalized) // 2

        for x in range(10 * fps):
            await writer.write(
                await config.png(  # type: ignore
                    cosmic_logo_config,
                    variant,
                    data={"offset": 180 * normalized[frame_offset + x]},
                )
            )

    return 0
