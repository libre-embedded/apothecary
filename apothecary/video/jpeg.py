"""
A module implementing JPEG-related interfaces.
"""

# built-in
import asyncio
from contextlib import suppress
from io import BytesIO
from typing import AsyncIterator, Optional

# third-party
from runtimepy.net.http.common import HEADER_LINESEP
from runtimepy.net.http.response import AsyncResponse


class StreamResponse(AsyncResponse):
    """Interface for asynchronous responses."""

    def __init__(
        self,
        queue: asyncio.Queue[bytes],
        boundary: str,
        stop: asyncio.Event,
        content: str = "image/jpeg",
    ) -> None:
        """Initialize this instance."""

        self.queue = queue
        self.stop = stop
        self.sep = HEADER_LINESEP.encode()
        self.header = (
            f"--{boundary}".encode()
            + self.sep
            + f"Content-Type: {content}".encode()
            + self.sep
        )

    async def size(self) -> Optional[int]:
        """Get this response's size."""
        return None

    def _payload(self, data: bytes) -> bytes:
        """Create the message payload for an image."""

        with BytesIO() as stream:
            # Header.
            stream.write(self.header)
            stream.write(f"Content-Length: {len(data)}".encode())
            stream.write(self.sep)
            stream.write(self.sep)

            # Payload.
            stream.write(data)
            stream.write(self.sep)
            return stream.getvalue()

    async def process(self) -> AsyncIterator[bytes]:
        """Yield chunks to write asynchronously."""

        # register thing ('data' dicts)

        with suppress(asyncio.CancelledError):
            while not self.stop.is_set():
                data = await self.queue.get()
                self.queue.task_done()
                if not data:
                    break
                yield self._payload(data)

        # de-register thing

        self.stop.set()
        while not self.queue.empty():
            await self.queue.get()
            self.queue.task_done()
