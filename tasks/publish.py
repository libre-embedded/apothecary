"""
A module implementing tasks to publish project videos.
"""

# built-in
import asyncio

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.asyncio.cli import run_command

# internal
from apothecary.obs.context import app_videos_path
from apothecary.youtube import thumbnail, upload

DEFAULT_DESCRIPTION = (
    "Stand with the Insurgency! https://github.com/sponsors/libre-embedded"
)
DEFAULT_KEYWORDS = [
    "cosmic",
    "insurgency",
    "urgently",
    "world",
    "need",
    "brain",
    "food",
    "earthling",
    "lame",
    "mood",
    "intergalactic",
    "comet",
]


async def update_thumbnail_wow(app: AppInfo) -> int:
    """Update YouTube video thumbnail."""

    to_upload = app_videos_path(app).joinpath("thumbnail", "variant0.png")
    assert to_upload.is_file(), to_upload

    thumbnail(to_upload, app.config_param("video_id", "", strict=True))

    return 0


async def upload_youtube_wow(app: AppInfo) -> int:
    """Perform YouTube upload."""

    # api_key = "AIzaSyCIsQ1WMz5P3p6vWMqHLTgYyj_BgeIqfYo"  # not used

    to_upload = list(app_videos_path(app).joinpath("cuts").iterdir())

    base = app.config_param("youtube_name", "", strict=True)
    desc = app.config_param("youtube_description", DEFAULT_DESCRIPTION)

    # should automate some of the tags for these
    keywords = app.config_param("youtube_keywords", DEFAULT_KEYWORDS).copy()

    upload(to_upload[0], f"{base} =", desc, *keywords)  # main-4k

    # upload(to_upload[1], f"{base} || Yellow", desc, *keywords)  # short1-4k
    # upload(to_upload[2], f"{base} || Purple", desc, *keywords)  # short2-4k

    return 0


async def upload_youtube_music(app: AppInfo) -> int:
    """Perform YouTube upload."""

    cuts = app_videos_path(app).joinpath("cuts")

    base = app.config_param("youtube_name", "", strict=True)
    desc = app.config_param("youtube_description", DEFAULT_DESCRIPTION)
    has_vocals = app.config_param("has_vocals", True)

    # should automate some of the tags for these
    keywords = app.config_param("youtube_keywords", DEFAULT_KEYWORDS).copy()

    upload(
        cuts.joinpath("main0-4k.avi"),
        f"{base} ={' Instrumental' if has_vocals else ''}",
        desc,
        *keywords,
        music=True,
    )
    upload(
        cuts.joinpath("short0-4k.avi"),
        f"{base} ||{' Instrumental' if has_vocals else ''}",
        desc,
        *keywords,
        music=True,
    )
    if has_vocals:
        upload(
            cuts.joinpath("main1-4k.avi"),
            f"{base} =",
            desc,
            *keywords,
            music=True,
        )
        upload(
            cuts.joinpath("short1-4k.avi"),
            f"{base} ||",
            desc,
            *keywords,
            music=True,
        )

    return 0


async def upscale_4k_music(app: AppInfo) -> int:
    """Perform 4K upscaling and uploading."""

    proj_dir = app_videos_path(app)

    iterations = 1
    if app.config_param("has_vocals", False):
        iterations += 1

    slice_idx = -2 * iterations
    raw = sorted(list(proj_dir.joinpath("recordings").iterdir())[slice_idx:])
    assert len(raw) == abs(slice_idx)

    width = app.config_param("canvas_width", 0, strict=True) * 2
    height = app.config_param("canvas_height", 0, strict=True) * 2

    tasks = []

    out_dir = proj_dir.joinpath("cuts")
    out_dir.mkdir(parents=True, exist_ok=True)

    for idx in range(iterations):
        output = out_dir.joinpath(f"main{idx}-4k.avi")
        if not output.is_file():
            tasks.append(
                run_command(
                    app.logger,
                    "ffmpeg",
                    "-i",
                    str(raw[0 + (2 * idx)]),
                    "-vf",
                    f"scale={width}x{height}",
                    "-lossless",
                    "1",
                    "-c:v",
                    "utvideo",
                    "-c:a",
                    "copy",
                    str(output),
                )
            )

        output = out_dir.joinpath(f"short{idx}-4k.avi")
        if not output.is_file():
            tasks.append(
                run_command(
                    app.logger,
                    "ffmpeg",
                    "-i",
                    str(raw[1 + (2 * idx)]),
                    "-vf",
                    f"scale={height}x{width}",
                    "-lossless",
                    "1",
                    "-c:v",
                    "utvideo",
                    "-c:a",
                    "copy",
                    str(output),
                )
            )

    if tasks:
        await asyncio.gather(*tasks)

    return 0


async def upscale_4k(app: AppInfo) -> int:
    """Perform 4K upscaling and uploading."""

    proj_dir = app_videos_path(app)
    raw = sorted(list(proj_dir.joinpath("recordings").iterdir())[-3:])
    assert len(raw) == 3

    base_width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True) * 2

    scale_str = f"scale={base_width*2}x{height}"
    short_str = f"scale={base_width}x{height}"

    tasks = []

    out_dir = proj_dir.joinpath("cuts")
    out_dir.mkdir(parents=True, exist_ok=True)

    output = out_dir.joinpath("main-4k.avi")
    if not output.is_file():
        tasks.append(
            run_command(
                app.logger,
                "ffmpeg",
                "-i",
                str(raw[0]),
                "-vf",
                scale_str,
                "-lossless",
                "1",
                "-c:v",
                "utvideo",
                "-c:a",
                "copy",
                str(output),
            )
        )

    output = out_dir.joinpath("short1-4k.avi")
    if not output.is_file():
        tasks.append(
            run_command(
                app.logger,
                "ffmpeg",
                "-i",
                str(raw[1]),
                "-vf",
                short_str,
                "-lossless",
                "1",
                "-c:v",
                "utvideo",
                "-c:a",
                "copy",
                str(output),
            )
        )

    output = out_dir.joinpath("short2-4k.avi")
    if not output.is_file():
        tasks.append(
            run_command(
                app.logger,
                "ffmpeg",
                "-i",
                str(raw[2]),
                "-vf",
                short_str,
                "-lossless",
                "1",
                "-c:v",
                "utvideo",
                "-c:a",
                "copy",
                str(output),
            )
        )

    if tasks:
        await asyncio.gather(*tasks)

    return 0
