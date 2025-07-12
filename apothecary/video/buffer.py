"""
A module implementing a simple video buffer.
"""

# built-in
import asyncio
from contextlib import contextmanager
from typing import Iterator


class FrameBuffer:
    """A class implementing a simple frame buffer."""

    def __init__(self) -> None:
        """Initialize this instance."""

        self.data = bytes()
        self.running = False
        self.events: dict[int, asyncio.Event] = {}
        self.curr = 1

    def update(self, data: bytes) -> None:
        """Update the latest frame."""

        self.data = data
        self.set(True)

    def set(self, state: bool) -> None:
        """Set the state of this buffer and update registered events."""

        self.running = state
        for event in self.events.values():
            event.set()

    def register(self) -> tuple[asyncio.Event, int]:
        """Register an event."""
        event = asyncio.Event()
        self.events[self.curr] = event
        idx = self.curr
        self.curr += 1
        return event, idx

    def unregister(self, ident: int) -> None:
        """Unregister an event."""

        event = self.events[ident]
        event.set()
        del self.events[ident]

    @contextmanager
    def context(self) -> Iterator["FrameBuffer"]:
        """Handle stopping this buffer as a managed context."""
        try:
            yield self
        finally:
            self.set(False)

    @contextmanager
    def registered(self) -> Iterator[asyncio.Event]:
        """Event registered as managed context."""

        event, ident = self.register()
        try:
            yield event
        finally:
            self.unregister(ident)
