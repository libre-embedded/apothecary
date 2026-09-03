"""
A module implementing interfaces for managing issuing OBS commands with
frame-specific timings.
"""

# built-in
from contextlib import contextmanager
from typing import Iterator

# internal
from apothecary.generated.enums.obs_media_input_action import (
    ObsMediaInputAction,
)
from apothecary.obs import (
    MAX_SLEEP_FRAMES,
    ObsActions,
    build_media_input_action,
    build_request,
    set_scene,
    sleep_frames,
)
from apothecary.obs.film import PLAY


class ObsActionBuilder:
    """
    A class implementing an interface for building OBS actions (for batch
    commanding)
    """

    def __init__(self, fps: int) -> None:
        """Initialize this instance."""

        self._actions: ObsActions = []
        self.fps = fps
        self.frame_index: int = 0

        self.transitions: dict[int, str] = {}
        self.source_actions: dict[
            int, list[tuple[str, ObsMediaInputAction]]
        ] = {}
        self.record_actions: dict[int, bool] = {}

    def reset(self) -> None:
        """Reset this instance."""

        self._actions = []
        self.frame_index = 0

    def build(self, pad_to_s: float = None) -> ObsActions:
        """Build OBS actions from timeline understanding."""

        self.reset()

        for idx in sorted(
            set(self.transitions.keys())
            | set(self.source_actions.keys())
            | set(self.record_actions.keys())
        ):
            if idx > self.frame_index:
                self.sleep(idx - self.frame_index)
            assert idx == self.frame_index

            if idx in self.source_actions:
                for name, action in self.source_actions[idx]:
                    self.source_action(name, action=action, track=False)

            if idx in self.record_actions:
                self.record_action(self.record_actions[idx], track=False)

            if idx in self.transitions:
                self.scene(self.transitions[idx], track=False)

        if pad_to_s:
            self.pad_to_s(pad_to_s)

        return self._actions

    @property
    def time_s(self) -> float:
        """Get the current time."""
        return self.frame_index / self.fps

    def sleep(self, frames: int) -> None:
        """Add a sleep action."""

        while frames > 0:
            iteration = min(frames, MAX_SLEEP_FRAMES)
            self._actions.append(sleep_frames(iteration)[1])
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

    def scene(self, name: str, track: bool = True) -> None:
        """Set the current scene."""

        if track:
            assert self.frame_index not in self.transitions, self.transitions[
                self.frame_index
            ]
            self.transitions[self.frame_index] = name

        self._actions.append(set_scene(name)[1])

    def record_action(self, state: bool, track: bool = True) -> None:
        """Perform a record action."""

        self._actions.append(
            build_request("StartRecord")[1]
            if state
            else build_request("StopRecord")[1]
        )
        if track:
            self.record_actions[self.frame_index] = state

    @contextmanager
    def recording(self, track: bool = True) -> Iterator[None]:
        """Recording start/stop context."""

        self.record_action(True, track=track)
        try:
            yield
        finally:
            self.record_action(False, track=track)

    def source_action(
        self,
        *names: str,
        action: ObsMediaInputAction = PLAY,
        track: bool = True,
        frame_index: int = None,
    ) -> None:
        """Perform actions on sources."""

        if frame_index is None:
            frame_index = self.frame_index

        self.source_actions.setdefault(frame_index, [])

        for name in names:
            self._actions.append(
                build_media_input_action(action, name=name)[1]
            )
            if track:
                self.source_actions[frame_index].append((name, action))

    def linear(self, *actions: str | float | int) -> None:
        """Handle linear actions."""

        for action in actions:
            if isinstance(action, str):
                self.scene(action)
            else:
                self.sleep_s(action)
