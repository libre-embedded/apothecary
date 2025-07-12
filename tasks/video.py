"""
A module implementing developmental video-creation interfaces.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack
from pathlib import Path
import shutil
from typing import Optional

# third-party
import aiofiles
from runtimepy.net.arbiter.info import AppInfo
from runtimepy.net.http.header import RequestHeader
from runtimepy.net.http.response import ResponseHeader
from runtimepy.net.server import RuntimepyServerConnection
from runtimepy.net.tcp.http import HttpResult
from vcorelib.logging import log_time
from vcorelib.math.constants import from_nanos
from vcorelib.math.time import TIMER

# internal
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config
from apothecary.video import video_writer
from apothecary.video.jpeg import StreamResponse


async def streaming(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    # replace this with something that can handle multiple clients + individual
    # client lifecycle
    queue: asyncio.Queue[bytes] = asyncio.Queue(maxsize=1)

    async def stream_handler(
        response: ResponseHeader,
        request: RequestHeader,
        data: Optional[bytearray],
    ) -> HttpResult:
        """Sample response."""

        del request
        del data

        # Initial headers.
        response["Age"] = "0"
        response["Cache-Control"] = "no-cache, private"
        response["Pragma"] = "no-cache"
        boundary = "FRAME"  # copied from mjpeg_server_2.py
        response["Content-Type"] = (
            f"multipart/x-mixed-replace; boundary={boundary}"
        )
        return StreamResponse(queue, boundary, app.stop)

    RuntimepyServerConnection.custom["/stream.mjpg"] = stream_handler

    iteration = 0
    variant = app.config_param("variant", "__root__")
    config = SvgenConfig(project=app.config_param("project", "guild"))

    with log_time(app.logger, "Creating frames", reminder=True):
        frames = await asyncio.gather(
            *(
                asyncio.create_task(
                    config.jpeg(
                        cosmic_logo_config, variant, data={"offset": x}
                    )
                )
                for x in range(360)
            )
        )
        num_frames = len(frames)

    direction = True
    while not app.stop.is_set():
        data = frames[
            iteration % num_frames if direction else -(iteration % num_frames)
        ]
        if data:
            await queue.put(data)
        iteration += 1
        await asyncio.sleep(1 / 240)

        if iteration % 360 == 0:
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
                    cosmic_logo_config, variant, data={"offset": x * scalar}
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
                        cosmic_logo_config,
                        variant=variant,
                        data={"offset": x * scalar},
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
                    cosmic_logo_config,
                    variant=variant,
                    data={"offset": x * scalar},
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
