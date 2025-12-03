"""
A module implementing an interface for managing animation sources in OBS.
"""

# built-in
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.dict.cache import FileCache
from vcorelib.io import ARBITER

# internal
from apothecary.audio import stereo_chunks
from apothecary.audio.path import audio_extracted
from apothecary.obs.film import RESTART, AudioMonitorType, ObsFilm
from apothecary.obs.time import ObsActionBuilder


class AnimationManager:
    """
    A class implementing an interface for managing restartable OBS animations.
    """

    def __init__(
        self,
        fps: int,
        film: ObsFilm,
        prefix: str,
        common_path: Path,
        windows_common: str,
        scene: str,
        *paths: Path,
    ) -> None:
        """Initialize this instance."""

        self.fps = fps
        self.film = film
        self.prefix = prefix
        self.paths = [*paths]
        self.common = common_path
        self.windows = windows_common
        self.scene = scene
        self.builder = ObsActionBuilder(self.fps)
        self.to_add: list[tuple[str, str]] = []

        # Load frame counts.
        self.counts: dict[str, dict[str, int]] = {}
        for key in ["inner", "intro", "outro"]:
            self.counts[key] = ARBITER.decode(  # type: ignore
                common_path.joinpath(key, "frame_counts.yaml"),
                require_success=True,
            ).data

        # Load durations.

    def stage_source(
        self, subdir: str, variant: str, stage: bool = True
    ) -> str:
        """Stage an animation source."""

        source = f"{subdir}_{variant}"
        if stage:
            self.to_add.append((subdir, variant))
        return source

    async def _source(self, subdir: str, variant: str) -> None:
        """Add animation source to OBS."""

        await self.film.create_input(
            self.stage_source(subdir, variant, stage=False),
            "ffmpeg_source",
            scene=self.scene,
            local_file=f"{self.windows}{subdir}\\{variant}",
            lock=True,
            restart_on_activate=False,
            hw_decode=True,
            mute=True,
            stop=True,
            tracks=[],
        )

    def stage_app_transitions(self, app: AppInfo) -> dict[str, str]:
        """Stage application transtion animations."""

        suffix = app.config_param("animation_suffix", "", strict=True)

        sources = {}
        for subdir, default in [
            ("intro", "1p0"),
            ("inner", "0p5"),
            ("outro", "1p0"),
        ]:
            variant = (
                f"16x9-{app.config_param(f'{subdir}_variant', 'wh')}-"
                f"{app.config_param(f'{subdir}_timing', default)}.{suffix}"
            )
            sources[subdir] = self.stage_source(subdir, variant)

        return sources

    @asynccontextmanager
    async def add_paths(
        self,
        duration_cache: Path,
        intro: str,
        inner: str,
        outro: str,
        game_volume: float = None,
        do_animations: bool = True,
    ) -> AsyncIterator[ObsActionBuilder]:
        """Add clip sources and get their durations."""

        all_durations = []
        async for pair in self.get_durations(duration_cache):
            all_durations.append(pair)

        # Handle opening.
        if do_animations:
            self.builder.source_action(intro, action=RESTART)
        self.builder.record_action(True)

        # Add sources in reverse order.
        for idx, (path, duration) in enumerate(reversed(all_durations)):
            # Add source.
            await self.film.create_input(
                path.name,
                "ffmpeg_source",
                scene=self.scene,
                local_file=f"{self.prefix}recordings\\{path.name}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[1],
                volume=game_volume,
                monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
                lock=True,
            )
            await self.film.pause_and_cursor(self.fps, path.name)

        # Allow more application-specific sources.
        yield self.builder

        # Add transition sources.
        for subdir, variant in self.to_add:
            await self._source(subdir, variant)

        # Play in correct order.
        for idx, (path, duration) in enumerate(all_durations):
            self.builder.source_action(path.name)

            if idx == len(all_durations) - 1:
                full = self.counts["outro"][outro.split("_")[1]]
                self.builder.sleep(duration - full)
                if do_animations:
                    self.builder.source_action(outro, action=RESTART)
                self.builder.sleep(full)
            else:
                full = self.counts["inner"][inner.split("_")[1]]
                self.builder.sleep(duration - (full // 2))
                if do_animations:
                    self.builder.source_action(inner, action=RESTART)
                self.builder.sleep(full // 2)

        self.builder.record_action(False)

        # Record movie.
        await self.film.conn.batch(*self.builder.build())

    async def get_durations(
        self, data: Path
    ) -> AsyncIterator[tuple[Path, int]]:
        """Count the number of frames in each path."""

        with FileCache(data).loaded() as durations:
            for recording in self.paths:
                if recording.name not in durations:
                    async with audio_extracted(
                        self.film.logger, recording
                    ) as audio:
                        with WaveReader.from_path(audio) as reader:
                            result = len(list(stereo_chunks(reader, self.fps)))
                            durations[recording.name] = result
                else:
                    result = durations[recording.name]  # type:  ignore

                yield recording, result
