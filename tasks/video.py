"""
A module implementing developmental video-creation interfaces.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack
from io import BytesIO
from pathlib import Path
import shutil
from typing import Any, AsyncIterator, Optional

# third-party
import aiofiles
from runtimepy.net.arbiter.info import AppInfo
from runtimepy.net.http.common import HEADER_LINESEP
from runtimepy.net.http.header import RequestHeader
from runtimepy.net.http.response import AsyncResponse, ResponseHeader
from runtimepy.net.server import RuntimepyServerConnection
from runtimepy.net.tcp.http import HttpResult
from vcorelib.logging import log_time
from vcorelib.math.constants import from_nanos
from vcorelib.math.time import TIMER

# internal
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config
from apothecary.video import video_writer


class StreamResponse(AsyncResponse):
    """Interface for asynchronous responses."""

    def __init__(
        self,
        queue: asyncio.Queue[dict[str, Any]],
        boundary: str,
        config: SvgenConfig,
        app: AppInfo,
    ) -> None:
        """Initialize this instance."""

        self.queue = queue
        self.sep = HEADER_LINESEP.encode()
        self.prefix = f"--{boundary}".encode() + self.sep
        self.config = config
        self.variant = app.config_param("variant", "__root__")
        self.app = app

    async def size(self) -> Optional[int]:
        """Get this response's size."""
        return None

    async def process(self) -> AsyncIterator[bytes]:
        """Yield chunks to write asynchronously."""

        # register thing ('data' dicts)

        while not self.app.stop.is_set():
            cfg = await self.queue.get()
            if not cfg:
                self.queue.task_done()
                break

            with BytesIO() as stream:
                stream.write(self.prefix)

                stream.write("Content-Type: image/jpeg".encode())
                stream.write(self.sep)

                data = await self.config.jpeg(
                    self.app.logger, cosmic_logo_config, self.variant, data=cfg
                )

                stream.write(f"Content-Length: {len(data)}".encode())
                stream.write(self.sep)

                stream.write(self.sep)

                stream.write(data)
                stream.write(self.sep)

                yield stream.getvalue()

            self.queue.task_done()

        # de-register thing


async def streaming(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=1)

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
        return StreamResponse(
            queue,
            boundary,
            SvgenConfig(project=app.config_param("project", "guild")),
            app,
        )

    RuntimepyServerConnection.custom["/stream.mjpg"] = stream_handler

    iteration = 0
    while not app.stop.is_set():
        await queue.put({"offset": iteration * 15})
        iteration += 1

    queue.put_nowait({})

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
                    app.logger,
                    cosmic_logo_config,
                    variant,
                    data={"offset": x * scalar},
                )
            )
            for x in range(count)
        ]
    ):
        async with aiofiles.open(
            output.joinpath(f"{idx}.jpg"), mode="wb"
        ) as output_fd:
            await output_fd.write(await task)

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
                        app.logger,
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
                    app.logger,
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
                paths[angle] = await tasks[angle]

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
