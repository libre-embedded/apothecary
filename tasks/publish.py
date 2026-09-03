"""
A module implementing tasks to publish project videos.
"""

# built-in
import asyncio
from datetime import timedelta
from os import linesep
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.asyncio.cli import run_command
from vcorelib.io import ARBITER

# internal
from apothecary.obs.context import app_videos_path
from apothecary.video import VIDEO_SUFFIX
from apothecary.youtube import async_thumbnail, async_upload
from tasks.thumbnail import (
    cod_thumbnail,
    mix_thumbnail,
    music_thumbnails,
    wow_thumbnail,
)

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
    "war",
    "power",
    "montage",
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
MIX_KEYWORDS = ["montage", "epic", "movie", "film", "cinema"]
COD_KEYWORDS = [
    "cod",
    "call of duty",
    "black ops",
    "modern warfare",
    "zombies",
    "shooter",
    "guns",
    "bullets",
    "inglorious bastards",
    "saving private ryan",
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


async def update_thumbnail_wow(app: AppInfo) -> int:
    """Update YouTube video thumbnail."""

    to_upload = app_videos_path(app).joinpath("thumbnail", "variant0.png")
    assert to_upload.is_file(), to_upload

    await async_thumbnail(
        to_upload, app.config_param("video_id", "", strict=True)
    )

    return 0


def youtube_url(ident: str, short: bool = False) -> str:
    """Get a youtu.be link."""
    return f"https://{'youtube.com/shorts' if short else 'youtu.be'}/{ident}"


def playlist_url(ident: str) -> str:
    """Get a YouTube playlist URL."""
    return f"https://youtube.com/playlist?list={ident}"


async def upload_youtube_wow(app: AppInfo) -> int:
    """Perform YouTube upload."""

    assert (await upscale_4k(app)) == 0

    # api_key = "AIzaSyCIsQ1WMz5P3p6vWMqHLTgYyj_BgeIqfYo"  # not used

    cuts = app_videos_path(app).joinpath("cuts")

    base = app.config_param("youtube_name_prefix", "") + app.config_param(
        "youtube_name", "", strict=True
    )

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

        desc_parts = [
            app.config_param("youtube_description", DEFAULT_DESCRIPTION)
        ]

        if name == "main":
            desc_parts.append(youtube_url(results["short1"]["id"], short=True))
            desc_parts.append(youtube_url(results["short2"]["id"], short=True))
            desc_parts.extend(
                [
                    playlist_url(x)
                    for x in app.config_param(
                        "wow_playlists", [""], strict=True
                    )
                ]
            )

        results[name] = await async_upload(
            path, title, (linesep + linesep).join(desc_parts), *keywords
        )

    # Set thumbnail for main video.
    await wow_thumbnail(app)
    await async_thumbnail(
        app_videos_path(app).joinpath("thumbnail", "variant0.png"),
        results["main"]["id"],
    )

    return 0


async def upload_youtube_cod(app: AppInfo) -> int:
    """Perform YouTube upload."""

    assert (await upscale_4k_cod(app)) == 0

    cuts = app_videos_path(app).joinpath("cuts")

    base = app.config_param("youtube_name_prefix", "") + app.config_param(
        "youtube_name", "", strict=True
    )

    keywords = app.config_param("youtube_keywords", [], strict=True)
    keywords.extend(COD_KEYWORDS.copy())
    keywords.extend(DEFAULT_KEYWORDS.copy())

    videos = {
        "short0": f"{base} ||",
        "main": f"{base} =",
    }
    results: dict[str, dict[str, Any]] = {}
    for name, title in videos.items():
        path = cuts.joinpath(f"{name}{VIDEO_SUFFIX}")
        assert path.is_file(), path

        desc_parts = [
            app.config_param("youtube_description", DEFAULT_DESCRIPTION)
        ]

        if name == "main":
            desc_parts.append(youtube_url(results["short0"]["id"], short=True))
            desc_parts.extend(
                [
                    playlist_url(x)
                    for x in app.config_param(
                        "cod_playlists", [""], strict=True
                    )
                ]
            )

        results[name] = await async_upload(
            path, title, (linesep + linesep).join(desc_parts), *keywords
        )

    # Set thumbnail for main video.
    await cod_thumbnail(app)
    await async_thumbnail(
        app_videos_path(app).joinpath("thumbnail", "variant0.png"),
        results["main"]["id"],
    )

    return 0


def youtube_mix_description(app: AppInfo) -> str:
    """Perform YouTube upload."""

    desc_parts = [app.config_param("youtube_description", DEFAULT_DESCRIPTION)]
    youtube_ids: list[str] = app.config_param("youtube_ids", [])

    # Build timeline.
    fps = app.config_param("fps", 1, strict=True)
    durations: dict[str, int] = ARBITER.decode(  # type: ignore
        app_videos_path(app).joinpath("durations.yaml"), require_success=True
    ).data
    start_frames: dict[str, int] = {}
    frame_cursor = 0
    for video in app.config_param("videos", [""], strict=True):
        if video not in start_frames:
            start_frames[video] = frame_cursor
        frame_cursor += durations[video]

    timeline_parts = []
    for video, (name, youtube_id) in app.config_param(
        "youtube_timeline", {"": ("", "")}, strict=True
    ).items():
        youtube_ids.append(youtube_id)
        start_time = timedelta(seconds=start_frames[video] // fps)
        timeline_parts.append(f"{start_time} {name}")

    desc_parts.append(linesep.join(timeline_parts))

    desc_parts.extend([youtube_url(str(x)) for x in youtube_ids])
    desc_parts.extend(
        [
            playlist_url(x)
            for x in app.config_param("wow_playlists", [""], strict=True)
        ]
    )
    return (linesep + linesep).join(desc_parts)


async def mix_description(app: AppInfo) -> int:
    """Perform YouTube upload."""

    print(youtube_mix_description(app))
    return 0


async def upload_youtube_mix(app: AppInfo) -> int:
    """Perform YouTube upload."""

    # no upscale step

    recordings = list(app_videos_path(app).joinpath("recordings").iterdir())
    assert len(recordings) == 1, recordings

    keywords = app.config_param("youtube_keywords", [], strict=True)
    keywords.extend(MIX_KEYWORDS.copy())
    keywords.extend(DEFAULT_KEYWORDS.copy())

    # Upload video.
    result = await async_upload(
        recordings[0],
        app.config_param("youtube_name", "", strict=True),
        youtube_mix_description(app),
        *keywords,
    )

    # Set thumbnail.
    await mix_thumbnail(app)
    await async_thumbnail(
        app_videos_path(app).joinpath("thumbnail", "variant0.png"),
        result["id"],
    )

    return 0


async def upload_youtube_music(app: AppInfo) -> int:
    """Perform YouTube upload."""

    assert (await upscale_4k_music(app)) == 0

    cuts = app_videos_path(app).joinpath("cuts")

    base = app.config_param("youtube_name_prefix", "") + app.config_param(
        "youtube_name", "", strict=True
    )
    desc = app.config_param("youtube_description", DEFAULT_DESCRIPTION)
    has_vocals = app.config_param("has_vocals", True)

    keywords = app.config_param("youtube_keywords", [], strict=True)
    keywords.extend(MUSIC_KEYWORDS.copy())
    keywords.extend(DEFAULT_KEYWORDS.copy())

    videos = {
        "short0": f"{base} ||{' Instrumental' if has_vocals else ''}",
        "main0": f"{base} ={' Instrumental' if has_vocals else ''}",
    }
    if has_vocals:
        videos["short1"] = f"{base} ||"
        videos["main1"] = f"{base} ="

    results: dict[str, dict[str, Any]] = {}
    for name, title in videos.items():
        path = cuts.joinpath(f"{name}{VIDEO_SUFFIX}")
        assert path.is_file(), path

        desc_parts = [desc]

        if name == "main0":
            desc_parts.append(youtube_url(results["short0"]["id"], short=True))
        elif name == "main1":
            desc_parts.append(youtube_url(results["main0"]["id"]))
            desc_parts.append(youtube_url(results["short1"]["id"], short=True))

        results[name] = await async_upload(
            path,
            title,
            (linesep + linesep).join(desc_parts),
            *keywords,
            music=True,
        )

    # Set thumbnail(s).
    await music_thumbnails(app)
    await async_thumbnail(
        app_videos_path(app).joinpath(
            "thumbnail", f"variant{'1' if has_vocals else '0'}.png"
        ),
        results["main0"]["id"],
    )
    if has_vocals:
        await async_thumbnail(
            app_videos_path(app).joinpath("thumbnail", "variant0.png"),
            results["main1"]["id"],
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


async def upscale_4k_cod(app: AppInfo) -> int:
    """Perform 4K upscaling and uploading."""

    proj_dir = app_videos_path(app)
    raw = sorted(list(proj_dir.joinpath("final").iterdir())[-2:])
    assert len(raw) == 2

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

    output = out_dir.joinpath(f"short0{VIDEO_SUFFIX}")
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
