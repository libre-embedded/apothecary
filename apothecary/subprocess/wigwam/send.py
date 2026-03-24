"""
A module implementing data sending interfaces for unix socket wigwam apps.
"""

# built-in
from asyncio import DatagramTransport
from contextlib import contextmanager
from io import BytesIO
from typing import Iterator

# third-party
from runtimepy.codec.protocol import Protocol
from runtimepy.codec.protocol.base import ProtocolPrimitive


def serialize_protocols(*protos: Protocol) -> bytes:
    """Get bytes for protocol instances."""

    with BytesIO() as stream:
        for proto in protos:
            proto.write_with_id(stream)
        return stream.getvalue()


class ProtocolSend:
    """An interface for sending protocol instances."""

    def __init__(self, proto: Protocol, transport: DatagramTransport) -> None:
        """Initialize this instance."""

        self.proto = proto
        self.transport = transport
        self.single_channel = True

        def forward_callback(_: float, __: float) -> None:
            """Send structure via unix socket."""
            if self.single_channel:
                self.forward()

        self.callback = forward_callback

    def send(self, data: dict[str, ProtocolPrimitive]) -> None:
        """Send new data."""

        with self.context():
            for name, value in data.items():
                self.proto[name] = value

    @contextmanager
    def context(self, send: bool = True) -> Iterator[None]:
        """Forward data only after context ends."""

        self.single_channel = False
        try:
            yield
        finally:
            if send:
                self.forward()
            self.single_channel = True

    def forward(self) -> None:
        """Send an instance."""
        self.transport.sendto(serialize_protocols(self.proto))
