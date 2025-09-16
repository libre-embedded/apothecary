"""
A module implementing interfaces for generating video data.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack
from pathlib import Path

# third-party
from vcorelib.logging import LoggerType

# internal
from apothecary.audio.path import audio_extracted
from apothecary.audio.sample import FrameDataGeneratorMeta, logo_graphic
from apothecary.svgen.config import SvgComposer, SvgenConfig

# need width and height, make this a named tuple
VideoSource = tuple[
    str, str, tuple[int, int], SvgComposer, FrameDataGeneratorMeta
]
VideoSources = dict[str, list[VideoSource]]


async def generate_videos(  # pylint: disable=too-many-locals
    logger: LoggerType,
    sources: VideoSources,
    videos_dir: Path,
    source_suffix: str,
    suffix: str,
    fps: int,
    filter_depth: int,
) -> dict[str, dict[str, Path]]:
    """Generate video variants."""

    outputs = {}

    async with AsyncExitStack() as stack:
        tasks = []
        audios = []
        videos = {}

        # Schedule audio extraction.
        for slug in sources:
            video = videos_dir.joinpath(f"{slug}.{source_suffix}")
            assert video.is_file(), video
            videos[slug] = video
            audios.append(
                asyncio.create_task(
                    stack.enter_async_context(audio_extracted(logger, video))
                )
            )

        # Generate all variants.
        for slug, audio in zip(sources, await asyncio.gather(*audios)):
            slug_data = {}
            for (
                project,
                variant,
                (width, height),
                compose,
                frame_data,
            ) in sources[slug]:
                video = videos[slug].with_name(f"{slug}_{variant}.{suffix}")
                slug_data[variant] = video
                tasks.append(
                    asyncio.create_task(
                        logo_graphic(
                            video,
                            SvgenConfig(project=project),
                            variant,
                            fps,
                            width,
                            height,
                            filter_depth=filter_depth,
                            audio=audio,
                            logger=logger,
                            compose=compose,
                            frame_data=frame_data,
                        )
                    )
                )
                logger.info("Created task for '%s'.", video)

            outputs[slug] = slug_data

        await asyncio.gather(*tasks)

    return outputs
