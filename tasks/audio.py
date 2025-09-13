"""
A module implementing audio processing interfaces.
"""

# built-in
from contextlib import AsyncExitStack
from pathlib import Path

# third-party
from quasimoto.wave.reader import WaveReader
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.asyncio.cli import run_command
from vcorelib.paths.context import tempfile

# internal
from apothecary.audio import normalized_left_right_balance
from apothecary.audio.path import audio_extracted
from apothecary.audio.sample import (
    default_frame_data_meta,
    logo_graphic,
    write_sample_wav,
)
from apothecary.svgen.config import SvgenConfig
from apothecary.svgen.symbols.cosmic import cosmic_logo_config
from apothecary.video import DEFAULT_FPS, video_writer
from apothecary.video.generate import generate_videos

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


async def generate_all(
    app: AppInfo,
) -> int:
    """Generate multiple graphical assets."""

    source_suffix = app.config_param("source_suffix", "avi")
    suffix = app.config_param("video_suffix", "webm")
    assert suffix != source_suffix

    fps = app.config_param("fps", DEFAULT_FPS)
    width = app.config_param("width", DEFAULT_LOGO_WIDTH)

    await generate_videos(
        app.logger,
        SvgenConfig(project="guild"),
        {
            "healer1": [
                ("circle", cosmic_logo_config, default_frame_data_meta),
                # background full
                # background half
            ],
            "dps1": [
                ("circle-yellow", cosmic_logo_config, default_frame_data_meta)
                # background full
                # background half
            ],
        },
        get_videos_dir(app),
        source_suffix,
        suffix,
        fps,
        width,
        width,
        fps // 20,
    )

    return 0


async def prod(app: AppInfo) -> int:
    """A developmental application."""

    videos_dir = get_videos_dir(app)

    source_suffix = app.config_param("source_suffix", "avi")
    suffix = app.config_param("video_suffix", "webm")
    assert suffix != source_suffix

    video = videos_dir.joinpath(
        f"{app.config_param('slug', '', strict=True)}.{source_suffix}"
    )
    assert video.is_file(), video

    # Extract audio-based animation parameters.
    async with audio_extracted(app.logger, video) as audio:
        fps = app.config_param("fps", DEFAULT_FPS)
        width = app.config_param("width", DEFAULT_LOGO_WIDTH)
        await logo_graphic(
            video.with_suffix(f".{suffix}"),
            SvgenConfig(project=app.config_param("project", "guild")),
            app.config_param("variant", "", strict=True),
            fps,
            width,
            width,
            filter_depth=fps // 20,
            audio=audio,
            logger=app.logger,
        )

    return 0


async def png_wav_webm(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    fps = app.config_param("fps", DEFAULT_FPS)
    width = DEFAULT_LOGO_WIDTH

    await logo_graphic(
        Path(f"test.{app.config_param('video_suffix', 'webm')}"),
        SvgenConfig(project=app.config_param("project", "guild")),
        app.config_param("variant", "__root__"),
        fps,
        width,
        width,
        filter_depth=fps // 12,
        add_audio=True,
    )

    return 0


async def dev(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project=app.config_param("project", "guild"))
    variant = app.config_param("variant", "__root__")
    fps = app.config_param("fps", DEFAULT_FPS)
    suffix = app.config_param("video_suffix", "webm")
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
