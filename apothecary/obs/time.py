"""
A module implementing interfaces for managing issuing OBS commands with
frame-specific timings.
"""

# built-in
from typing import Any

# internal
from apothecary.generated.enums.obs_media_input_action import (
    ObsMediaInputAction,
)
from apothecary.obs import build_media_input_action, set_scene, sleep_frames
from apothecary.obs.film import PLAY


class ObsActionBuilder:
    """
    A class implementing an interface for building OBS actions (for batch
    commanding)
    """

    def __init__(self, fps: int) -> None:
        """Initialize this instance."""

        self.actions: list[dict[str, Any]] = []
        self.fps = fps
        self.frame_index: int = 0

        # need an interface to accept transitions by time (frame number
        # ideally), then construct exact sleep times algorithmically
        self.transitions: dict[int, str] = {}

    @property
    def time_s(self) -> float:
        """Get the current time."""
        return self.frame_index / self.fps

    def sleep(self, frames: int) -> None:
        """Add a sleep action."""

        while frames > 0:
            iteration = min(frames, 10000)
            self.actions.append(sleep_frames(frames)[1])
            frames -= iteration
            self.frame_index += iteration

    def pad_to_s(self, time_s: float) -> float:
        """Pad to a specific duration."""

        assert time_s >= self.time_s, (time_s, self.time_s)
        to_pad = time_s - self.time_s
        self.sleep_s(to_pad)
        return to_pad

    def sleep_s(self, time_s: float) -> None:
        """Add a sleep action."""

        self.sleep(round(time_s * self.fps))

    def scene(self, name: str) -> None:
        """Set the current scene."""

        assert self.frame_index not in self.transitions, self.transitions[
            self.frame_index
        ]
        self.actions.append(set_scene(name)[1])
        self.transitions[self.frame_index] = name

    def source_action(
        self, *names: str, action: ObsMediaInputAction = PLAY
    ) -> None:
        """Perform actions on sources."""

        for name in names:
            self.actions.append(build_media_input_action(action, name=name)[1])

    def linear(self, *actions: str | float | int) -> None:
        """Handle linear actions."""

        for action in actions:
            if isinstance(action, str):
                self.scene(action)
            else:
                self.sleep_s(action)
