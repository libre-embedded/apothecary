"""
A module implementing developmental video-creation interfaces.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack
from pathlib import Path
import shutil

# third-party
import aiofiles
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.logging import log_time
from vcorelib.math.constants import from_nanos
from vcorelib.math.time import TIMER

# internal
from apothecary.svgen.config import SvgenConfig, null_composer
from apothecary.svgen.symbols.cosmic import cosmic_logo_config2
from apothecary.video import video_writer
from apothecary.video.jpeg import stream_handler


async def bmp(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    variant = app.config_param("variant", "__root__")
    config = SvgenConfig(project=app.config_param("project", "guild"))

    data = await config.bmp(
        null_composer, variant, composer2=cosmic_logo_config2
    )
    assert data is not None
    with Path("test.bmp").open("wb") as path_fd:
        path_fd.write(data)

    return 0


async def streaming(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    variant = app.config_param("variant", "__root__")
    config = SvgenConfig(project=app.config_param("project", "guild"))

    with log_time(app.logger, "Creating frames", reminder=True):
        frames = await asyncio.gather(
            *(
                asyncio.create_task(
                    config.jpeg(
                        null_composer,
                        variant,
                        data={"offset": x},
                        composer2=cosmic_logo_config2,
                    )
                )
                for x in range(360)
            )
        )
        num_frames = len(frames)

    direction = True
    iteration = 0
    with stream_handler("stream").context() as buffer:
        while not app.stop.is_set():
            data = frames[
                (
                    iteration % num_frames
                    if direction
                    else -(iteration % num_frames)
                )
            ]
            if not data:
                break

            buffer.update(data)
            await asyncio.shield(asyncio.sleep(1 / 240))

            iteration += 1
            if iteration % 720 == 0:
                direction = not direction

    return 0


async def jpeg(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    project = app.config_param("project", "guild")
    cfg = SvgenConfig(project=project)
    variant = app.config_param("variant", "__root__")

    output = Path("build", "svgen", project, "tmp")
    shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)

    scalar = 12
    count = 360 // scalar
    for idx, task in enumerate(
        [
            asyncio.create_task(
                cfg.jpeg(
                    null_composer,
                    variant,
                    data={"offset": x * scalar},
                    composer2=cosmic_logo_config2,
                )
            )
            for x in range(count)
        ]
    ):
        async with aiofiles.open(
            output.joinpath(f"{idx}.jpg"), mode="wb"
        ) as output_fd:
            result = await task
            if result is not None:
                await output_fd.write()

    return 0


async def ephemeral_png_video(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    project = app.config_param("project", "guild")
    cfg = SvgenConfig(project=project)
    variant = app.config_param("variant", "__root__")

    frame_count = 0

    async with AsyncExitStack() as stack:
        writer = await stack.enter_async_context(
            video_writer(Path("build", "svgen", project, "rotate"), app.logger)
        )
        scalar = 4
        count = 360 // scalar

        # Start all frame tasks.
        tasks = {
            x: asyncio.create_task(
                stack.enter_async_context(
                    cfg.ephemeral_png(
                        null_composer,
                        variant=variant,
                        data={"offset": x * scalar},
                        composer2=cosmic_logo_config2,
                    )
                )
            )
            for x in range(count)
        }

        with TIMER.measure_ns() as token:
            paths = {}
            for angle in range(count):
                paths[angle] = await tasks[angle]
                with log_time(app.logger, "imwrite %s", paths[angle]):
                    await writer.imwrite(paths[angle])
                frame_count += 1
            for angle in reversed(range(count)):
                with log_time(app.logger, "imwrite %s", paths[angle]):
                    await writer.imwrite(paths[angle])
                frame_count += 1

        app.logger.info(
            "%f frames encoded per second.",
            frame_count / from_nanos(TIMER.result(token)),
        )

    return 0


async def png_video(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    project = app.config_param("project", "guild")
    cfg = SvgenConfig(project=project)
    variant = app.config_param("variant", "__root__")

    frame_count = 0

    async with AsyncExitStack() as stack:
        writer = await stack.enter_async_context(
            video_writer(
                Path("build", "svgen", project, "rotate2"), app.logger
            )
        )
        scalar = 4
        count = 360 // scalar

        # Start all frame tasks.
        tasks = {
            x: asyncio.create_task(
                cfg.png(
                    null_composer,
                    variant=variant,
                    data={"offset": x * scalar},
                    composer2=cosmic_logo_config2,
                )
            )
            for x in range(count)
        }

        with TIMER.measure_ns() as token:
            paths = {}
            for angle in range(count):
                result = await tasks[angle]
                assert result
                paths[angle] = result

                with log_time(app.logger, "frame"):
                    await writer.write(paths[angle])
                frame_count += 1
            for angle in reversed(range(count)):
                with log_time(app.logger, "frame"):
                    await writer.write(paths[angle])
                frame_count += 1

        app.logger.info(
            "%f frames encoded per second.",
            frame_count / from_nanos(TIMER.result(token)),
        )

    return 0


async def video_writer_sample(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    base = Path("build", "svgen", "guild")

    frame1 = base.joinpath("guild-16x9", "guild-16x9-1920x1080.png")
    frame2 = base.joinpath(
        "guild-16x9-yellow", "guild-16x9-yellow-1920x1080.png"
    )

    async with video_writer(Path("test"), app.logger) as writer:
        for _ in range(5):
            for frame in [frame1, frame2]:
                for _ in range(60):
                    await writer.imwrite(frame)

    return 0
