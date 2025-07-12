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
from runtimepy.net.http.header import RequestHeader
from runtimepy.net.http.response import AsyncResponse, ResponseHeader
from runtimepy.net.server import RuntimepyServerConnection
from runtimepy.net.tcp.http import HttpResult

# internal
from apothecary.video.buffer import FrameBuffer


class StreamResponse(AsyncResponse):
    """Interface for asynchronous responses."""

    def __init__(
        self, buffer: FrameBuffer, boundary: str, content: str = "image/jpeg"
    ) -> None:
        """Initialize this instance."""

        self.buffer = buffer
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

        with self.buffer.registered() as event:
            with suppress(asyncio.CancelledError):
                while self.buffer.running:
                    await event.wait()
                    event.clear()
                    yield self._payload(self.buffer.data)


def stream_handler(name: str, suffix: str = "mjpg") -> FrameBuffer:
    """Create a stream handler from a frame buffer."""

    buffer = FrameBuffer()

    async def handler(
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
        return StreamResponse(buffer, boundary)

    path = f"/{name}.{suffix}"
    assert path not in RuntimepyServerConnection.custom, path
    RuntimepyServerConnection.custom[path] = handler

    return buffer
