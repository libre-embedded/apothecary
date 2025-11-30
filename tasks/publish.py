"""
A module implementing tasks to publish project videos.
"""

# built-in
import asyncio
from os import linesep
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.asyncio.cli import run_command

# internal
from apothecary.obs.context import app_videos_path
from apothecary.youtube import thumbnail, upload
from tasks.thumbnail import music_thumbnails, wow_thumbnail

DEFAULT_DESCRIPTION = (
    "Stand with the Insurgency! https://github.com/sponsors/libre-embedded"
)
DEFAULT_KEYWORDS = [
    "cosmic",
    "insurgency",
    "brain food",
    "earthling",
    "intergalactic",
    "comet",
    "gladiator",
    "spacex",
    "amazon",
    "pyramids",
    "pyramidal power",
    "God",
]
WOW_KEYWORDS = [
    "world of warcraft",
    "pvp",
    "player versus player",
    "arena",
    "controller",
    "gamepad",
    "horde",
    "alliance",
]
MUSIC_KEYWORDS = [
    "music",
    "beats",
    "lo-fi",
    "hi-fi",
    "fresh",
    "hip-hop",
    "metal",
    "rock",
    "drums",
    "bass",
    "edm",
    "blues",
    "bluesy",
    "guitar",
    "keyboard",
    "synth",
    "roland",
    "aesop",
    "a$ap",
]
VIDEO_SUFFIX = "-4k.avi"


async def update_thumbnail_wow(app: AppInfo) -> int:
    """Update YouTube video thumbnail."""

    to_upload = app_videos_path(app).joinpath("thumbnail", "variant0.png")
    assert to_upload.is_file(), to_upload

    thumbnail(to_upload, app.config_param("video_id", "", strict=True))

    return 0


def youtube_url(ident: str, short: bool = False) -> str:
    """Get a youtu.be link."""
    return f"https://{'youtube.com/shorts' if short else 'youtu.be'}/{ident}"


def playlist_url(ident: str) -> str:
    """Get a YouTube playlist URL."""
    return f"https://youtube.com/playlist?list={ident}"


async def upload_youtube_wow(app: AppInfo) -> int:
    """Perform YouTube upload."""

    # api_key = "AIzaSyCIsQ1WMz5P3p6vWMqHLTgYyj_BgeIqfYo"  # not used

    cuts = app_videos_path(app).joinpath("cuts")

    base = app.config_param("youtube_name", "", strict=True)
    desc = app.config_param("youtube_description", DEFAULT_DESCRIPTION)

    keywords = app.config_param("youtube_keywords", [], strict=True)
    keywords.extend(WOW_KEYWORDS.copy())
    keywords.extend(DEFAULT_KEYWORDS.copy())

    videos = {
        "short1": f"{base} || Yellow",
        "short2": f"{base} || Purple",
        "main": f"{base} =",
    }
    results: dict[str, dict[str, Any]] = {}
    for name, title in videos.items():
        path = cuts.joinpath(f"{name}{VIDEO_SUFFIX}")
        assert path.is_file(), path

        if name == "main":
            assert "short1" in results and "short2" in results, results
            results[name] = upload(
                path,
                title,
                # Add links to shorts in description.
                (linesep + linesep).join(
                    [
                        desc,
                        youtube_url(results["short1"]["id"], short=True),
                        youtube_url(results["short2"]["id"], short=True),
                    ]
                    + [
                        playlist_url(x)
                        for x in app.config_param(
                            "wow_playlists", [""], strict=True
                        )
                    ]
                ),
                *keywords,
            )
        else:
            results[name] = upload(path, title, desc, *keywords)

        app.logger.info(results[name])

    # Set thumbnail for main video.
    await wow_thumbnail(app)
    thumbnail(
        app_videos_path(app).joinpath("thumbnail", "variant0.png"),
        results["main"]["id"],
    )

    return 0


async def upload_youtube_music(app: AppInfo) -> int:
    """Perform YouTube upload."""

    cuts = app_videos_path(app).joinpath("cuts")

    base = app.config_param("youtube_name", "", strict=True)
    desc = app.config_param("youtube_description", DEFAULT_DESCRIPTION)
    has_vocals = app.config_param("has_vocals", True)

    keywords = app.config_param("youtube_keywords", [], strict=True)
    keywords.extend(MUSIC_KEYWORDS.copy())
    keywords.extend(DEFAULT_KEYWORDS.copy())

    videos = {
        "main0": f"{base} ={' Instrumental' if has_vocals else ''}",
        "short0": f"{base} ||{' Instrumental' if has_vocals else ''}",
    }
    if has_vocals:
        videos["main1"] = f"{base} ="
        videos["short1"] = f"{base} ||"

    results = {}
    for name, title in videos.items():
        path = cuts.joinpath(f"{name}{VIDEO_SUFFIX}")
        assert path.is_file(), path
        results[name] = upload(path, title, desc, *keywords, music=True)

    app.logger.info(results)

    await music_thumbnails(app)
    # set thumbnails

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
        output = out_dir.joinpath(f"main{idx}{VIDEO_SUFFIX}")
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

        output = out_dir.joinpath(f"short{idx}{VIDEO_SUFFIX}")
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

    output = out_dir.joinpath(f"main{VIDEO_SUFFIX}")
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

    output = out_dir.joinpath(f"short1{VIDEO_SUFFIX}")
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

    output = out_dir.joinpath(f"short2{VIDEO_SUFFIX}")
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
