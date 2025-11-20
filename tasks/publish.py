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


async def upload_youtube(app: AppInfo) -> int:
    """Perform YouTube upload."""

    del app

    return 0


async def upscale_4k_music(app: AppInfo) -> int:
    """Perform 4K upscaling and uploading."""

    proj_dir = app_videos_path(app)
    raw = sorted(list(proj_dir.joinpath("recordings").iterdir())[-2:])
    assert len(raw) == 2

    width = app.config_param("canvas_width", 0, strict=True) * 2
    height = app.config_param("canvas_height", 0, strict=True) * 2

    tasks = []

    output = proj_dir.joinpath("main-4k.avi")
    if not output.is_file():
        tasks.append(
            run_command(
                app.logger,
                "ffmpeg",
                "-i",
                str(raw[0]),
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

    output = proj_dir.joinpath("short-4k.avi")
    if not output.is_file():
        tasks.append(
            run_command(
                app.logger,
                "ffmpeg",
                "-i",
                str(raw[1]),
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

    output = proj_dir.joinpath("main-4k.avi")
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

    output = proj_dir.joinpath("short1-4k.avi")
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

    output = proj_dir.joinpath("short2-4k.avi")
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
