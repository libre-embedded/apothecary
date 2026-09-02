"""
A module implementing automation for recording sub-clips from raw recordings.
"""

# built-in
import asyncio
from pathlib import Path
from shutil import rmtree
from typing import AsyncIterator, Optional

# third-party
from experimental_lowqa.prompts import async_boolean_select
from quasimoto.wave.reader import WaveReader
from quasimoto.wave.writer import WaveWriter
from runtimepy.net.arbiter.info import AppInfo
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command
from vcorelib.dict.cache import FileCache
from vcorelib.paths.context import tempfile

# internal
from apothecary.audio.config import game_volume
from apothecary.audio.path import extract_audio
from apothecary.gak.obs import BORDER_PX
from apothecary.obs.animations import AnimationManager
from apothecary.obs.clips import ObsClips, count_clips
from apothecary.obs.context import (
    app_common_path,
    app_videos_path,
    app_windows_common,
    obs_film,
)
from apothecary.obs.film import AudioMonitorType, ObsFilm
from apothecary.obs.settings import VideoType
from apothecary.obs.time import ObsActionBuilder
from apothecary.svgen.animations import default_frame_data_meta
from apothecary.svgen.animations.border import (
    animated_border_config,
    border_frame_data_meta,
)
from apothecary.svgen.animations.logo import music_frame_data_meta
from apothecary.svgen.symbols.cosmic import cosmic_logo_config
from apothecary.video.generate import VideoSources, generate_videos
from apothecary.video.measure import count_frames
from apothecary.youtube import MAX_SHORT_S


async def animate_game(app: AppInfo) -> int:
    """Create game-audio animations."""

    logo_width = app.config_param("logo_width", 0, strict=True)

    canvas_width, canvas_height = VideoType.STANDARD.width_height(app)

    color = app.config_param("game_color", "", strict=True)
    border_project = app.config_param("border_project", "", strict=True)
    logo_project = app.config_param("game_logo_project", "", strict=True)

    sources: VideoSources = {
        "game": [
            (
                logo_project,
                f"circle-{color}",
                (logo_width, logo_width),
                cosmic_logo_config,
                default_frame_data_meta,
            ),
            (
                border_project,
                color,
                (canvas_width, canvas_height),
                animated_border_config,
                border_frame_data_meta,
            ),
            (
                border_project,
                f"{color}-half",
                (canvas_width // 2, canvas_height),
                animated_border_config,
                border_frame_data_meta,
            ),
        ]
    }

    # Add music animation sources.
    music_path = instrumental_path(app)
    if music_path.is_file():
        music = music_path.with_suffix("").name
        border_variant = app.config_param("border_variant", "", strict=True)
        sources[music] = [
            (
                logo_project,
                f"circle-{app.config_param('music_color', '', strict=True)}",
                (logo_width, logo_width),
                cosmic_logo_config,
                music_frame_data_meta,
            ),
            (
                border_project,
                border_variant,
                (canvas_width, canvas_height),
                animated_border_config,
                border_frame_data_meta,
            ),
            (
                border_project,
                f"{border_variant}-half",
                (canvas_width // 2, canvas_height),
                animated_border_config,
                border_frame_data_meta,
            ),
        ]

    await generate_videos(
        app.logger,
        sources,
        app_videos_path(app),
        app.config_param("audio_suffix", "", strict=True),
        app.config_param("animation_suffix", "", strict=True),
        app.config_param("fps", 0, strict=True),
        app.config_param("animation_filter_depth", 0, strict=True),
    )

    return 0


def instrumental_path(app: AppInfo) -> Path:
    """Get the path to a video project's instrumental."""

    return app_videos_path(app).joinpath(
        f"{app.config_param('videos_subdir', '', strict=True)}"
        f"_instrumental.{app.config_param('audio_suffix', '', strict=True)}"
    )


async def cod_prod(  # pylint: disable=too-many-locals
    app: AppInfo, scene: str, kind: VideoType, record_audio: bool = False
) -> None:
    """Run main video sequence."""

    async with obs_film(
        app, kind=kind, recordings_name=scene, record_audio=record_audio
    ) as (
        film,
        prefix,
    ):
        await film.add_scene(scene, switch=True)

        base = app_videos_path(app)

        # switch to using concatenated video
        recordings_dir = "recordings"
        animations = AnimationManager(
            app.config_param("fps", 0, strict=True),
            film,
            prefix,
            app_common_path(app),
            app_windows_common(app),
            scene,
            *list(base.joinpath(recordings_dir).iterdir()),
        )

        # Do film.
        sources = animations.stage_app_transitions(app, kind)
        async with animations.add_paths(
            kind,
            base.joinpath(f"{recordings_dir}_durations.yaml"),
            sources["intro"],
            sources["inner"],
            sources["outro"],
            app.config_param("clips", [(0, 0)], strict=True),
            game_volume=game_volume(app),
        ) as builder:
            color = app.config_param("game_color", "", strict=True)
            suffix = app.config_param("animation_suffix", "", strict=True)
            logo_width = app.config_param("logo_width", 0, strict=True)
            canvas_width, _ = kind.width_height(app)

            # Game logo source.
            source = "game_logo"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=animations.scene,
                local_file=f"{prefix}game_circle-{color}.{suffix}",
                restart_on_activate=False,
                hw_decode=True,
                tracks=[],
                mute=True,
            )
            await film.set_transform(
                item_id,
                scene=scene,
                lock=True,
                positionY=BORDER_PX,
                positionX=canvas_width - (logo_width + BORDER_PX),
            )
            await film.pause_and_cursor(animations.fps, source)
            builder.source_action(source)

            # Game border source.
            source = "game_border"
            await film.create_input(
                source,
                "ffmpeg_source",
                scene=animations.scene,
                local_file=f"{prefix}game_{color}"
                f"{'-half' if kind == VideoType.HALF_SHORT else ''}.{suffix}",
                restart_on_activate=False,
                hw_decode=True,
                tracks=[],
                mute=True,
                lock=True,
            )
            await film.pause_and_cursor(animations.fps, source)
            builder.source_action(source)

            # Add configured audio tracks.
            async for source in add_config_audio_tracks(
                app, film, scene, prefix, animations.fps, tracks=[1, 2]
            ):
                builder.source_action(source)

            # Add music animation sources.
            music_path = instrumental_path(app)
            if music_path.is_file():
                source = "audio"  # could allow for N tracks at some point
                await film.create_input(
                    source,
                    "ffmpeg_source",
                    scene=scene,
                    local_file=f"{prefix}{music_path.name}",
                    lock=True,
                    restart_on_activate=False,
                    hw_decode=True,
                    tracks=[1, 2],
                    volume=app.config_param("music_volume", None),
                    monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
                )
                await film.pause_and_cursor(animations.fps, source)
                builder.source_action(source)

                music = music_path.with_suffix("").name

                source = "music_logo"
                _, item_id = await film.create_input(
                    source,
                    "ffmpeg_source",
                    scene=animations.scene,
                    local_file=f"{prefix}{music}_circle-"
                    f"{app.config_param('music_color', '', strict=True)}."
                    f"{suffix}",
                    restart_on_activate=False,
                    hw_decode=True,
                    tracks=[],
                    mute=True,
                )
                await film.set_transform(
                    item_id,
                    scene=scene,
                    lock=True,
                    positionY=BORDER_PX,
                    positionX=BORDER_PX,
                )
                await film.pause_and_cursor(animations.fps, source)
                builder.source_action(source)

                source = "music_border"
                await film.create_input(
                    source,
                    "ffmpeg_source",
                    scene=animations.scene,
                    local_file=f"{prefix}{music}_"
                    f"{app.config_param('border_variant', '', strict=True)}"
                    f"{'-half' if kind == VideoType.HALF_SHORT else ''}."
                    f"{suffix}",
                    restart_on_activate=False,
                    hw_decode=True,
                    tracks=[],
                    mute=True,
                    lock=True,
                )
                await film.pause_and_cursor(animations.fps, source)
                builder.source_action(source)


async def cod_promote_latest_music(app: AppInfo) -> int:
    """Prompt for promotion of the latest music recording."""

    path = instrumental_path(app)

    # Determine if an existing file needs to be overwritten.
    if path.is_file():
        if not await async_boolean_select(
            f"File '{path.name}' exists. Remove existing?"
        ):
            return 1

        path.unlink()

    result = await async_boolean_select(
        "Use latest music recording for project?"
    )
    if result:
        await run_command(
            app.logger,
            "ffmpeg",
            "-i",
            str(
                sorted(list(app_videos_path(app).joinpath("music").iterdir()))[
                    -1
                ]
            ),
            "-map",
            "0:a:1",
            "-vn",
            str(path),
        )
        assert path.is_file(), path

    return 0 if result else 1


async def add_config_audio_tracks(
    app: AppInfo, film: ObsFilm, scene: str, prefix: str, fps: int, **kwargs
) -> AsyncIterator[str]:
    """Add configured audio track sources."""

    base = app_videos_path(app)

    volume: float
    name: str
    suffix = app.config_param("audio_suffix", "", strict=True)
    for name, volume in app.config_param("audio_tracks", {}).items():
        source = f"audio_{name}"
        path = base.joinpath(f"{name}.{suffix}")
        assert path.is_file(), path

        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{prefix}{path.name}",
            lock=True,
            restart_on_activate=False,
            hw_decode=True,
            volume=volume,
            monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
            **kwargs,
        )
        await film.pause_and_cursor(fps, source)
        yield source


async def sound_check(app: AppInfo, scene: str, kind: VideoType) -> int:
    """Perform soundcheck."""

    async with obs_film(
        app,
        kind=kind,
        recordings_name=scene,
        record_audio=app.config_param("record_audio", True),
    ) as (film, prefix):
        await film.add_scene(scene, switch=True)

        kwargs = {"tracks": [1], "looping": True}
        fps = app.config_param("fps", 0, strict=True)

        source = "concatenated"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=scene,
            local_file=f"{prefix}concatenated.avi",
            restart_on_activate=False,
            hw_decode=True,
            lock=True,
            volume=game_volume(app),
            monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
            **kwargs,  # type: ignore
        )
        await film.pause_and_cursor(fps, source)
        sources = [source]

        # Add configured audio tracks.
        async for source in add_config_audio_tracks(
            app,
            film,
            scene,
            prefix,
            fps,
            **kwargs,
        ):
            sources.append(source)

        # Un-pause sources.
        builder = ObsActionBuilder(fps)
        builder.source_action(*sources)
        await film.conn.batch(*builder.build())

        while not await async_boolean_select("Sound check complete?"):
            pass

    return 0


async def cod_sound_check(app: AppInfo) -> int:
    """Combine clips."""

    await sound_check(app, "music", VideoType.STANDARD)

    return 0


async def cod_music(app: AppInfo) -> int:
    """Combine clips."""

    scene = "music"
    kind = VideoType.STANDARD

    await sound_check(app, scene, kind)

    # Has to be done manually.
    while not await async_boolean_select(
        "Mixer USB IN set TO MON && recording output using 3 audio channels?"
    ):
        pass

    # Attempt until the iteration is accepted.
    result = 1
    while result != 0:
        await cod_prod(
            app,
            scene,
            kind,
            record_audio=app.config_param("record_audio", True),
        )
        result = await cod_promote_latest_music(app)
    return result


async def cod_draft(app: AppInfo) -> int:
    """Combine clips."""

    await cod_prod(app, "draft", VideoType.STANDARD)

    return 0


async def cod_final(app: AppInfo) -> int:
    """Combine clips."""

    # Animate music.
    await animate_game(app)

    # could mute aux input and switch to only 1 audio channel
    for kind in [VideoType.STANDARD, VideoType.HALF_SHORT]:
        await cod_prod(app, "final", kind)

    return 0


async def combine_clips(
    recordings_dir: str, output_name: str, app: AppInfo
) -> None:
    """Combine clips."""

    base = app_videos_path(app)

    video_suffix = "avi"
    output = base.joinpath(f"{output_name}.{video_suffix}")
    if output.is_file():
        return

    recordings = list(base.joinpath(recordings_dir).iterdir())
    assert len(recordings) == len(app.config_param("clips", [], strict=True))

    if len(recordings) == 1:
        recordings[0].rename(output)
        return

    # Create concatenated video if necessary.
    first_pass = base.joinpath(f"{output_name}_first_pass.{video_suffix}")
    if not first_pass.is_file():
        with tempfile(suffix=".txt") as list_file:
            with list_file.open("w", encoding=DEFAULT_ENCODING) as path_fd:
                for path in recordings:
                    path_fd.write(f"file '{path}'\n")

            assert (
                await run_command(
                    app.logger,
                    "ffmpeg",
                    "-nostdin",
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(list_file),
                    "-c",
                    "copy",
                    str(first_pass),
                )
            ).proc.returncode == 0

    # Get fixed + concatenated audio.
    audio = await fix_audio(app, recordings_dir)
    assert audio.is_file(), audio

    # Do combination.
    assert (
        await run_command(
            app.logger,
            "ffmpeg",
            "-nostdin",
            "-y",
            "-i",
            str(audio),
            "-i",
            str(first_pass),
            "-c",
            "copy",
            str(output),
        )
    ).proc.returncode == 0

    # Remove concatenated audio file and other intermediaries.
    audio.unlink()
    first_pass.unlink()
    rmtree(base.joinpath(f"{recordings_dir}_raw"))
    rmtree(base.joinpath(f"{recordings_dir}_fixed"))


async def duo_combiner(app: AppInfo) -> int:
    """Combine clips."""

    await asyncio.gather(
        *(
            combine_clips(f"{source}_full_clips", source, app)
            for source in ["dps1", "healer1"]
        )
    )

    return 0


async def duo_validator(app: AppInfo) -> int:
    """Combine clips."""

    base = app_videos_path(app)

    clip_durations = []
    for start, end in app.config_param("clips", [(0, 0)], strict=True):
        clip_durations.append(end - start)

    with FileCache(base.joinpath("clip_durations.yaml")).loaded() as data:
        for source in ["dps1", "healer1"]:
            clips: dict[str, int] = data.setdefault(source, {})  # type: ignore

            # Verify the correct number of clips are present.
            clip_paths = list(base.joinpath(f"{source}_full_clips").iterdir())
            assert len(clip_durations) == len(clip_paths), (
                len(clip_durations),
                len(clip_paths),
            )

            # Verify individual clip durations.
            for idx, (duration, path) in enumerate(
                zip(clip_durations, clip_paths)
            ):
                if path.name not in clips:
                    clips[path.name] = await count_frames(
                        path, logger=app.logger
                    )

                assert duration == clips[path.name], (
                    idx,
                    path,
                    duration,
                    clips[path.name],
                )

            # Verify concatenated source duration.
            concat = base.joinpath(f"{source}.avi")
            if concat.name not in clips:
                clips[concat.name] = await count_frames(
                    concat, logger=app.logger
                )

            total_duration = sum(clip_durations)
            assert total_duration == clips[concat.name], (
                total_duration,
                clips[concat.name],
            )

    return 0


async def combiner(app: AppInfo) -> int:
    """Combine clips."""

    output = "concatenated"
    await combine_clips("recordings", output, app)

    # Extract audio and create animations.
    await handle_game_audio(app)

    return 0


async def handle_game_audio(app: AppInfo) -> int:
    """Combine clips."""

    base = app_videos_path(app)

    suffix = app.config_param("audio_suffix", "", strict=True)
    output = base.joinpath(f"game.{suffix}")
    if not output.is_file():
        source = base.joinpath("concatenated.avi")
        assert source.is_file(), source
        await extract_audio(app.logger, source, output)
        await animate_game(app)

    return 0


async def count(app: AppInfo) -> int:
    """Count configured clip duration."""

    duration = count_clips(
        app.config_param("fps", 1, strict=True),
        *app.config_param("clips", [[0, 0]], strict=True),  # type: ignore
        logger=app.logger,
    )

    assert duration <= MAX_SHORT_S, duration

    return 0


async def create_cut_source(main: Path, app: AppInfo, **kwargs) -> None:
    """Create recordings for configured clips using provided video source."""

    assert main.is_file(), main

    async with obs_film(app, kind=VideoType.STANDARD, **kwargs) as (
        film,
        prefix,
    ):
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
            hw_decode=True,
            tracks=[1],
            lock=True,
        )

        fps = app.config_param("fps", 0, strict=True)
        await film.pause_and_cursor(fps, source)

        builder = ObsActionBuilder(fps)
        builder.source_action(source)
        for idx, segment in enumerate(
            app.config_param("clips", [[0, 0]], strict=True)
        ):
            # Handle 3 frame difference in range versus final video clip.
            start = segment[0] - 1
            end = segment[1] + 1
            if idx % 2 == 0:
                start -= 1
            else:
                end += 1

            builder.record_actions[start] = True
            builder.record_actions[end] = False

        await film.conn.batch(*builder.build())


async def cutter(app: AppInfo) -> int:
    """Cut clips."""

    assert (await count(app)) == 0

    # Use first file found.
    main = None
    for item in app_videos_path(app).iterdir():
        if item.name.endswith(".avi"):
            main = item
            break
    assert main is not None

    await create_cut_source(main, app)

    return 0


async def duo_cutter(app: AppInfo) -> int:
    """Cut clips."""

    base = app_videos_path(app)
    for source in ["dps1_full", "healer1_full"]:
        await create_cut_source(
            base.joinpath(f"{source}.avi"),
            app,
            recordings_name=f"{source}_clips",
        )
        await asyncio.sleep(2)

    return 0


async def viewer(app: AppInfo) -> int:
    """View clips."""

    # Wait for stop button press.
    clips = list(app.search_structs(ObsClips))[0]
    await clips.exit.wait()

    return 0


def is_single_zero_cross(
    current: int, previous: Optional[int], threshold: int
) -> bool:
    """Determine if current and previous sample indicate zero cross."""

    result = abs(current) <= threshold

    if not result and previous is not None:
        # pylint: disable=chained-comparison
        result = (current >= 0 and previous <= 0) or (
            current <= 0 and previous >= 0
        )
        # pylint: enable=chained-comparison

    return result


def zero_extend(
    samples: list[tuple[int, int]],
    zero_cross_offset: int,
    missing_samples: int,
) -> None:
    """Perform zero extension on raw audio samples."""

    zero = (0, 0)

    # Pad zeroes.
    last_idx = len(samples) - 1
    for idx in range(zero_cross_offset):
        samples[last_idx - idx] = zero

    # Pad missing samples.
    for idx in range(missing_samples):
        samples.append(zero)


async def fix_audio(  # pylint: disable=too-many-locals,too-many-statements
    app: AppInfo, recordings_dir: str
) -> Path:
    """Fix audio for concatenation."""

    base = app_videos_path(app)
    wav_dir = base.joinpath(f"{recordings_dir}_raw")
    wav_dir.mkdir(exist_ok=True)

    fixed_dir = base.joinpath(f"{recordings_dir}_fixed")
    fixed_dir.mkdir(exist_ok=True)

    fps = app.config_param("fps", 0, strict=True)
    sample_rate = app.config_param("audio_sample_rate", 0, strict=True)
    assert sample_rate % fps == 0, (fps, sample_rate)
    samples_per_frame = sample_rate // fps
    suffix = app.config_param("audio_suffix", "", strict=True)

    # Populate clip duration data.
    assert await durations(app, recordings_dir=recordings_dir) == 0

    fixed_files: list[Path] = []
    data: dict[str, int]
    with FileCache(  # type: ignore
        base.joinpath(f"{recordings_dir}_durations.yaml"),
    ).loaded() as data:
        for item in base.joinpath(recordings_dir).iterdir():
            wav_file = wav_dir.joinpath(item.with_suffix(f".{suffix}").name)
            if not wav_file.is_file():
                await extract_audio(app.logger, item, wav_file)

            if wav_file.name not in data:
                with WaveReader.from_path(wav_file) as reader:
                    assert reader.sample_rate == sample_rate
                    data[wav_file.name] = reader.num_samples

            video_frames = data[item.name] * samples_per_frame
            audio_frames = data[wav_file.name]

            # Should never be more audio than video.
            assert video_frames >= audio_frames, (video_frames, audio_frames)

            missing_samples = video_frames - audio_frames

            fixed_file = fixed_dir.joinpath(wav_file.name)
            fixed_files.append(fixed_file)
            if not missing_samples or fixed_file.is_file():
                continue

            # Create extended output.
            zero_cross_thresh = app.config_param(
                "audio_zero_cross_threshold", 0, strict=True
            )
            max_zero_frames = app.config_param(
                "max_zero_frames", 0.0, strict=True
            )
            with WaveReader.from_path(wav_file) as reader:
                assert reader.channels == 2, reader.channels

                # Determine number of samples to back track.
                samples: list[tuple[int, int]] = list(
                    reader.samples,  # type: ignore
                )

            zero_cross_offset = 0
            prev_left = None
            prev_right = None
            found = False
            for left, right in reversed(samples):
                if is_single_zero_cross(
                    left, prev_left, zero_cross_thresh
                ) and is_single_zero_cross(
                    right, prev_right, zero_cross_thresh
                ):
                    found = True

                    # Go back to previous point if it's closer to zero
                    # in magnitude.
                    if prev_left is not None and prev_right is not None:
                        if abs(left) + abs(right) > abs(prev_left) + abs(
                            prev_right
                        ):
                            zero_cross_offset -= 1

                    break

                zero_cross_offset += 1
                prev_left = left
                prev_right = right

            # Ensure valid candidate found.
            assert (
                found
                and zero_cross_offset < max_zero_frames * samples_per_frame
            ), (
                found,
                zero_cross_offset,
                (zero_cross_offset / samples_per_frame) - max_zero_frames,
            )

            zero_extend(samples, zero_cross_offset, missing_samples)

            assert len(samples) == video_frames

            with WaveWriter.from_path(fixed_file) as writer:
                writer.write(samples)

        # Create concatenated audio file.
        concat_audio = base.joinpath(f"{recordings_dir}.{suffix}")
        if not concat_audio.is_file():
            with tempfile(suffix=".txt") as list_file:
                with list_file.open("w", encoding=DEFAULT_ENCODING) as path_fd:
                    for path in fixed_files:
                        path_fd.write(f"file '{path}'\n")

                assert (
                    await run_command(
                        app.logger,
                        "ffmpeg",
                        "-nostdin",
                        "-y",
                        "-f",
                        "concat",
                        "-safe",
                        "0",
                        "-i",
                        str(list_file),
                        "-c",
                        "copy",
                        str(concat_audio),
                    )
                ).proc.returncode == 0

    return concat_audio


async def durations(app: AppInfo, recordings_dir: str = "recordings") -> int:
    """Populate durations YAML."""

    scene = "final"
    base = app_videos_path(app)

    async with obs_film(
        app, kind=VideoType.STANDARD, recordings_name=scene
    ) as (film, prefix):
        await film.add_scene(scene, switch=True)

        animations = AnimationManager(
            app.config_param("fps", 0, strict=True),
            film,
            prefix,
            app_common_path(app),
            app_windows_common(app),
            scene,
            *list(base.joinpath(recordings_dir).iterdir()),
        )

        async for _ in animations.verify_durations(
            base.joinpath(f"{recordings_dir}_durations.yaml"),
            app.config_param("clips", [(0, 0)], strict=True),
        ):
            pass

    return 0
