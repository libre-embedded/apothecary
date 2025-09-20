"""
A module implementing audio processing interfaces.
"""

# built-in
import asyncio
from contextlib import AsyncExitStack
from pathlib import Path

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.asyncio.cli import run_command
from vcorelib.logging import LoggerType, log_time
from vcorelib.paths.context import tempfile

# internal
from apothecary.audio import (
    linear_normalize,
    normalized_left_right_balance,
    normalized_left_right_balance_chunks,
    normalized_volume_chunks,
    one_half_centered_normalize,
    stereo_chunks,
)
from apothecary.audio.path import audio_extracted
from apothecary.audio.sample import logo_graphic, write_sample_wav
from apothecary.svgen.animations import default_frame_data_meta
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config
from apothecary.video import DEFAULT_FPS, video_writer
from apothecary.video.generate import (
    VideoSource,
    VideoSources,
    generate_videos,
)
from tasks.svg import animated_border_config, border_frame_data_meta

# use config 'logo_width'
DEFAULT_LOGO_WIDTH = 256


async def synth(app: AppInfo) -> int:
    """A developmental application."""

    write_sample_wav(Path("test.wav"), app.config_param("fps", DEFAULT_FPS))

    return 0


def get_videos_dir(app: AppInfo) -> Path:
    """Get videos directory."""

    # "/mnt/c/Users/vaugh/Videos"
    result = Path(
        app.config_param(
            "videos_dir", Path.home().joinpath("mnt", "cosmic_pi", "wow")
        )
    ).joinpath(app.config_param("videos_subdir", ""))

    assert result.is_dir(), result
    return result


SOURCES: dict[str, dict[str, VideoSource]] = {
    "healer1": {
        "logo": (
            "guild",
            "circle",
            (DEFAULT_LOGO_WIDTH, DEFAULT_LOGO_WIDTH),
            cosmic_logo_config,
            default_frame_data_meta,
        ),
        "border-full": (
            "guild_animated_borders",
            "purple",
            (1920, 1080),
            animated_border_config,
            border_frame_data_meta,
        ),
        "border-half": (
            "guild_animated_borders",
            "half",
            (1920 // 2, 1080),
            animated_border_config,
            border_frame_data_meta,
        ),
    },
    "dps1": {
        "logo": (
            "guild",
            "circle-yellow",
            (DEFAULT_LOGO_WIDTH, DEFAULT_LOGO_WIDTH),
            cosmic_logo_config,
            default_frame_data_meta,
        ),
        "border-full": (
            "guild_animated_borders",
            "yellow",
            (1920, 1080),
            animated_border_config,
            border_frame_data_meta,
        ),
        "border-half": (
            "guild_animated_borders",
            "yellow-half",
            (1920 // 2, 1080),
            animated_border_config,
            border_frame_data_meta,
        ),
    },
}


async def generate_all(
    app: AppInfo,
) -> int:
    """Generate multiple graphical assets."""

    source_suffix = app.config_param("source_suffix", "avi")
    suffix = app.config_param("animation_suffix", "", strict=True)
    assert suffix != source_suffix

    fps = app.config_param("fps", DEFAULT_FPS)
    filter_depth = app.config_param("animation_filter_depth", 0, strict=True)

    sources: VideoSources = {}
    slugs: list[str]
    key: str
    for key, slugs in app.config_param("sources", {}).items():
        sources.setdefault(key, [])
        for slug in slugs:  # type: ignore
            sources[key].append(SOURCES[key][slug])

    await generate_videos(
        app.logger,
        sources,
        get_videos_dir(app),
        source_suffix,
        suffix,
        fps,
        filter_depth,
    )

    return 0


class AudioAnalysis:
    """A class implementing audio-data analysis interfaces."""

    def __init__(self, path: Path, fps: int, filter_depth: int) -> None:
        """Initialize this instance."""

        with WaveReader.from_path(path) as reader:
            self.chunks = list(stereo_chunks(reader, fps))
            self.balance = normalized_left_right_balance_chunks(
                self.chunks, filter_depth=filter_depth
            )
            self.volume = normalized_volume_chunks(
                self.chunks, filter_depth=filter_depth
            )

    @staticmethod
    async def load(
        logger: LoggerType, fps: int, *videos: Path, filter_depth: int = 0
    ) -> list["AudioAnalysis"]:
        """Load analyzed audio from video files."""

        async with AsyncExitStack() as stack:
            return [
                AudioAnalysis(audio, fps, filter_depth)
                for audio in await asyncio.gather(
                    *(
                        stack.enter_async_context(
                            audio_extracted(logger, video)
                        )
                        for video in videos
                    )
                )
            ]

    @staticmethod
    def two_track_balance(
        track1: "AudioAnalysis",
        track2: "AudioAnalysis",
        normalize: bool = True,
    ) -> list[float]:
        """Get a balance parameter from two tracks."""

        num_frames = min(len(track1.balance), len(track2.balance))

        balance = []
        min_val = None
        max_val = None
        for idx in range(num_frames):
            result = track2.balance[idx] - track1.balance[idx]

            if min_val is None:
                min_val = result
            else:
                min_val = min(min_val, result)
            if max_val is None:
                max_val = result
            else:
                max_val = max(max_val, result)

            balance.append(result)

        if normalize:
            assert min_val is not None
            assert max_val is not None
            balance = one_half_centered_normalize(balance, min_val, max_val)

        return balance

    @staticmethod
    def n_track_volume(
        *tracks: "AudioAnalysis", normalize: bool = True
    ) -> list[float]:
        """Get normalized volume for N tracks."""

        volume = []
        min_val = None
        max_val = None

        num_tracks = len(tracks)
        for idx in range(min(*(len(track.volume) for track in tracks))):
            val = sum(track.volume[idx] for track in tracks) / num_tracks
            if min_val is None:
                min_val = val
            else:
                min_val = min(min_val, val)

            if max_val is None:
                max_val = val
            else:
                max_val = max(max_val, val)
            volume.append(val)

        if normalize:
            assert min_val is not None
            assert max_val is not None
            volume = linear_normalize(volume, min_val, max_val)

        return volume

    @staticmethod
    def balance_volume(
        track1: "AudioAnalysis",
        track2: "AudioAnalysis",
        normalize: bool = True,
    ) -> tuple[list[float], list[float]]:
        """Get balance and volume from two different stereo audio tracks."""

        num_frames = min(len(track1.balance), len(track2.balance))

        volume = []
        min_val = None
        max_val = None
        for idx in range(num_frames):
            val = (track1.volume[idx] + track2.volume[idx]) / 2
            if min_val is None:
                min_val = val
            else:
                min_val = min(min_val, val)

            if max_val is None:
                max_val = val
            else:
                max_val = max(max_val, val)
            volume.append(val)

        if normalize:
            assert min_val is not None
            assert max_val is not None
            volume = linear_normalize(volume, min_val, max_val)

        balance = AudioAnalysis.two_track_balance(
            track1, track2, normalize=normalize
        )
        volume = AudioAnalysis.n_track_volume(track1, track2, normalize=True)
        assert len(balance) == len(volume)
        return balance, volume


async def transitions(app: AppInfo) -> int:
    """Working on automating transitions."""

    source_suffix = app.config_param("source_suffix", "avi")
    video_dir = get_videos_dir(app)

    with log_time(
        app.logger, "Deriving two-track balance and volume", reminder=True
    ):
        tracks = await AudioAnalysis.load(
            app.logger,
            app.config_param("fps", DEFAULT_FPS),
            *[
                video_dir.joinpath(f"{slug}.{source_suffix}")
                for slug in ["healer1", "dps1"]
            ],
            filter_depth=app.config_param(
                "animation_filter_depth", 0, strict=True
            ),
        )

        balance, volume = AudioAnalysis.balance_volume(tracks[0], tracks[1])
        print(balance)
        print(volume)

    return 0


async def prod(app: AppInfo) -> int:
    """A developmental application."""

    videos_dir = get_videos_dir(app)

    source_suffix = app.config_param("source_suffix", "avi")
    suffix = app.config_param("animation_suffix", "", strict=True)
    assert suffix != source_suffix

    video = videos_dir.joinpath(
        f"{app.config_param('slug', '', strict=True)}.{source_suffix}"
    )
    assert video.is_file(), video

    # Extract audio-based animation parameters.
    async with audio_extracted(app.logger, video) as audio:
        fps = app.config_param("fps", DEFAULT_FPS)
        width = app.config_param("logo_width", 0, strict=True)
        await logo_graphic(
            video.with_suffix(f".{suffix}"),
            SvgenConfig(project=app.config_param("project", "guild")),
            app.config_param("variant", "", strict=True),
            fps,
            width,
            width,
            filter_depth=app.config_param(
                "animation_filter_depth", 0, strict=True
            ),
            audio=audio,
            logger=app.logger,
        )

    return 0


async def png_wav_webm(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    fps = app.config_param("fps", 0, strict=True)
    width = app.config_param("logo_width", 0, strict=True)

    await logo_graphic(
        Path(f"test.{app.config_param('animation_suffix', '', strict=True)}"),
        SvgenConfig(project="guild"),
        "circle",
        fps,
        width,
        width,
        filter_depth=app.config_param(
            "animation_filter_depth", 0, strict=True
        ),
        add_audio=True,
    )

    return 0


async def dev(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project=app.config_param("project", "guild"))
    variant = app.config_param("variant", "__root__")
    fps = app.config_param("fps", DEFAULT_FPS)
    suffix = app.config_param("animation_suffix", "", strict=True)
    fourcc = app.config_param("fourcc", "VP90")

    async with AsyncExitStack() as stack:
        audio_path = Path(app.config_param("wav", ""))
        if not audio_path.is_file():
            audio_path = stack.enter_context(tempfile(suffix=".wav"))
            write_sample_wav(audio_path, fps)

        v_path = stack.enter_context(tempfile(suffix=f".{suffix}"))
        async with video_writer(
            v_path, app.logger, fps=fps, suffix=suffix, fourcc=fourcc
        ) as writer:
            assert str(v_path) == writer.path_str

            with WaveReader.from_path(audio_path) as reader:
                normalized = normalized_left_right_balance(reader, fps)

            # iterate in nprocs chunks, schedule all then wait for them all
            for idx, item in enumerate(normalized):
                raw = await config.png(
                    cosmic_logo_config, variant, data={"offset": 180 * item}
                )
                assert raw is not None
                await writer.write(raw)
                print(f"frame {idx}/{len(normalized)}")

        await run_command(
            app.logger,
            "ffmpeg",
            "-y",
            "-i",
            str(audio_path),
            "-i",
            str(v_path),
            "-c:v",
            "copy",
            f"test.{suffix}",
        )

    return 0
