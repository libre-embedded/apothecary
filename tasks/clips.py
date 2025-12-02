"""
A module implementing automation for recording sub-clips from raw recordings.
"""

# built-in
from pathlib import Path
from typing import AsyncIterator

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.io import ARBITER
from vcorelib.math import nano_str
from vcorelib.math.constants import to_nanos

# internal
from apothecary.audio import stereo_chunks
from apothecary.audio.path import audio_extracted
from apothecary.obs.clips import ObsClips
from apothecary.obs.context import (
    app_common_path,
    app_videos_path,
    app_windows_common,
    obs_film,
)
from apothecary.obs.film import RESTART, ObsFilm
from apothecary.obs.settings import VideoType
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

    async def add_paths(self, intro: str, inner: str, outro: str) -> None:
        """Add clip sources and get their durations."""

        all_durations = []
        async for pair in self.get_durations():
            all_durations.append(pair)

        # Handle opening.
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
                lock=True,
            )
            await self.film.pause_and_cursor(self.fps, path.name)

        # add animation sources
        for subdir, variant in self.to_add:
            await self._source(subdir, variant)

        # Play in correct order.
        for idx, (path, duration) in enumerate(all_durations):
            self.builder.source_action(path.name)

            if idx == len(all_durations) - 1:
                full = self.counts["outro"][outro.split("_")[1]]
                self.builder.sleep(duration - full)
                self.builder.source_action(outro, action=RESTART)
                self.builder.sleep(full)
            else:
                full = self.counts["inner"][inner.split("_")[1]]
                self.builder.sleep(duration - (full // 2))
                self.builder.source_action(inner, action=RESTART)
                self.builder.sleep(full // 2)

        self.builder.record_action(False)

        # Record movie.
        await self.film.conn.batch(*self.builder.build())

    async def get_durations(self) -> AsyncIterator[tuple[Path, int]]:
        """Count the number of frames in each path."""

        for recording in self.paths:
            async with audio_extracted(self.film.logger, recording) as audio:
                with WaveReader.from_path(audio) as reader:
                    yield recording, len(list(stereo_chunks(reader, self.fps)))


async def combiner(app: AppInfo) -> int:
    """Combine clips."""

    recordings = list(app_videos_path(app).joinpath("recordings").iterdir())
    assert len(recordings) == len(app.config_param("clips", [], strict=True))

    scene = "combiner"

    async with obs_film(
        app, kind=VideoType.STANDARD, recordings_name=scene
    ) as (
        film,
        prefix,
    ):
        await film.add_scene(scene, switch=True)

        animations = AnimationManager(
            app.config_param("fps", 0, strict=True),
            film,
            prefix,
            app_common_path(app),
            app_windows_common(app),
            scene,
            *recordings,
        )

        suffix = app.config_param("animation_suffix", "", strict=True)

        # Add animation sources.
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
            sources[subdir] = animations.stage_source(subdir, variant)

        # Do film.
        await animations.add_paths(
            sources["intro"], sources["inner"], sources["outro"]
        )

    # extract game audio

    return 0


async def count(app: AppInfo) -> int:
    """Count configured clip duration."""

    duration = 0.0
    for segment in app.config_param("clips", [[0, 0]], strict=True):
        duration += segment[1] - segment[0]
    # convert to seconds
    duration /= app.config_param("fps", 1, strict=True)

    app.logger.info(
        "Total clip time: %ss.", nano_str(to_nanos(duration), True)
    )

    return 0


async def cutter(app: AppInfo) -> int:
    """Cut clips."""

    main = None
    for item in app_videos_path(app).iterdir():
        if item.name.endswith(".avi"):
            main = item
            break
    assert main is not None

    async with obs_film(app, kind=VideoType.STANDARD) as (film, prefix):
        scene = "clips"
        await film.add_scene(scene, switch=True)

        # Add main clip.
        source = "main"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=prefix + main.name,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1],
            lock=True,
        )

        fps = app.config_param("fps", 0, strict=True)
        await film.pause_and_cursor(fps, source)

        builder = ObsActionBuilder(fps)
        builder.source_action(source)
        for segment in app.config_param("clips", [[0, 0]], strict=True):
            builder.record_actions[segment[0]] = True
            builder.record_actions[segment[1]] = False

        await film.conn.batch(*builder.build())

    return 0


async def viewer(app: AppInfo) -> int:
    """View clips."""

    # Wait for stop button press.
    clips = list(app.search_structs(ObsClips))[0]
    await clips.async_init_env()  # libre-embedded/runtimepy/pull/340
    await clips.exit.wait()

    return 0
