"""
A module implementing JPEG-related interfaces.
"""

# built-in
import asyncio
from contextlib import suppress
from io import BytesIO
from typing import Any, AsyncIterator, Optional

# third-party
from runtimepy.net.http.common import HEADER_LINESEP
from runtimepy.net.http.response import AsyncResponse

# internal
from apothecary.svgen.config import SvgComposer, SvgenConfig


class StreamResponse(AsyncResponse):
    """Interface for asynchronous responses."""

    def __init__(
        self,
        queue: asyncio.Queue[dict[str, Any]],
        boundary: str,
        config: SvgenConfig,
        variant: str,
        stop: asyncio.Event,
        composer: SvgComposer,
    ) -> None:
        """Initialize this instance."""

        self.queue = queue
        self.sep = HEADER_LINESEP.encode()
        self.prefix = f"--{boundary}".encode() + self.sep
        self.config = config
        self.variant = variant
        self.stop = stop
        self.composer = composer

    async def size(self) -> Optional[int]:
        """Get this response's size."""
        return None

    def _payload(self, data: bytes) -> bytes:
        """Create the message payload for an image."""

        with BytesIO() as stream:
            stream.write(self.prefix)

            stream.write("Content-Type: image/jpeg".encode())
            stream.write(self.sep)

            stream.write(f"Content-Length: {len(data)}".encode())
            stream.write(self.sep)

            stream.write(self.sep)

            stream.write(data)
            stream.write(self.sep)

            return stream.getvalue()

    async def process(self) -> AsyncIterator[bytes]:
        """Yield chunks to write asynchronously."""

        # register thing ('data' dicts)

        with suppress(asyncio.CancelledError):
            while not self.stop.is_set():
                cfg = await self.queue.get()
                self.queue.task_done()

                data = await self.config.jpeg(
                    self.composer, self.variant, data=cfg
                )

                if not data:
                    break

                yield self._payload(data)

        # de-register thing

        self.stop.set()
        while not self.queue.empty():
            await self.queue.get()
            self.queue.task_done()
