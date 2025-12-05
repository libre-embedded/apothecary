"""
A module implementing intro video generating interfaces.
"""

# built-in
import asyncio
from pathlib import Path

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.dict.cache import FileCache

# internal
from apothecary.audio.sample import logo_graphic
from apothecary.obs.context import (
    app_common_path,
    app_videos_path,
    common_overlay_path,
)
from apothecary.svgen.animations import (
    intro_frame_data_bw_meta,
    intro_frame_data_meta,
    outro_frame_data_bw_meta,
    outro_frame_data_bw_meta_no_alpha,
    outro_frame_data_meta,
    outro_frame_data_meta_no_alpha,
    time_percent,
)
from apothecary.svgen.animations.text import (
    compose_text,
    overlay_frame_data_meta,
    overlay_frame_data_meta_no_percent,
)
from apothecary.svgen.config import SvgenConfig


async def generate_common_overlay(app: AppInfo) -> int:
    """Generate an overlay for generic video use."""

    fps = app.config_param("fps", 0, strict=True)

    await logo_graphic(
        common_overlay_path(app),
        SvgenConfig(project="text"),
        "frame_info_overlay",
        fps,
        app.config_param("canvas_width", 0, strict=True),
        app.config_param("canvas_height", 0, strict=True),
        compose=compose_text,
        frame_data=overlay_frame_data_meta_no_percent,
        raw=time_percent(fps, 60 * 30),  # 30 minutes
    )

    return 0


async def generate_overlay(app: AppInfo) -> int:
    """A developmental application."""

    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)
    fps = app.config_param("fps", 0, strict=True)

    base = app_videos_path(app)

    await logo_graphic(
        base.joinpath(f"overlay.{suffix}"),
        SvgenConfig(project="text"),
        "frame_info_overlay",
        fps,
        width,
        height,
        compose=compose_text,
        frame_data=overlay_frame_data_meta,
        raw=time_percent(
            fps, app.config_param("action_time_s", 0, strict=True)
        ),
    )

    return 0


async def generate_no_alpha_outros(  # pylint: disable=too-many-locals
    app: AppInfo,
) -> int:
    """Generate outros with no alpha channel."""

    fps = app.config_param("fps", 0, strict=True)
    intro_project = app.config_param("intro_project", "", strict=True)
    cfg_width = app.config_param("canvas_width", 0, strict=True)
    cfg_height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    base = app_common_path(app)
    durations = [0.5, 1, 1.5, 3]
    variants = [
        (
            "16x9-circle",
            (cfg_width, cfg_height),
            outro_frame_data_meta_no_alpha,
        ),
        (
            "16x9-circle-yellow",
            (cfg_width, cfg_height),
            outro_frame_data_meta_no_alpha,
        ),
        (
            "16x9-wh",
            (cfg_width, cfg_height),
            outro_frame_data_bw_meta_no_alpha,
        ),
        (
            "16x9-bl",
            (cfg_width, cfg_height),
            outro_frame_data_bw_meta_no_alpha,
        ),
    ]

    tasks: dict[str, asyncio.Task[int]] = {}

    subdir = base.joinpath("outro")
    subdir.mkdir(parents=True, exist_ok=True)
    for variant, (width, height), outro_meta in variants:
        for duration in durations:
            duration *= 2
            base_name = f"{variant}-{str(duration).replace('.', 'p')}"
            name = f"{base_name}-no-alpha-4k.{suffix}"
            output = subdir.joinpath(name)
            if not output.is_file():
                tasks[name] = asyncio.create_task(
                    logo_graphic(
                        output,
                        SvgenConfig(project=intro_project),
                        variant,
                        fps,
                        width * 2,
                        height * 2,
                        frame_data=outro_meta,
                        raw=time_percent(
                            fps,
                            duration,
                            outro_linger_s=app.config_param(
                                "outro_linger_s", None
                            ),
                        ),
                    )
                )

    await asyncio.gather(*tasks.values())

    # Update frame count database.
    cache = FileCache(base.joinpath("outro", "frame_counts.yaml"))
    async with cache.loaded_async() as data:
        for key, task in tasks.items():
            data[key] = task.result()

    return 0


# pylint: disable=too-many-statements,too-many-branches
async def generate_common_intro_outro(  # pylint: disable=too-many-locals
    app: AppInfo,
) -> int:
    """Generate shared intro and outro videos."""

    fps = app.config_param("fps", 0, strict=True)
    intro_project = app.config_param("intro_project", "", strict=True)
    cfg_width = app.config_param("canvas_width", 0, strict=True)
    cfg_height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    base = app_common_path(app)
    durations = [0.5, 1, 1.5, 3]
    variants = [
        (
            "16x9-circle",
            (cfg_width, cfg_height),
            intro_frame_data_meta,
            outro_frame_data_meta,
        ),
        (
            "16x9-circle-yellow",
            (cfg_width, cfg_height),
            intro_frame_data_meta,
            outro_frame_data_meta,
        ),
        (
            "16x9-wh",
            (cfg_width, cfg_height),
            intro_frame_data_bw_meta,
            outro_frame_data_bw_meta,
        ),
        (
            "16x9-bl",
            (cfg_width, cfg_height),
            intro_frame_data_bw_meta,
            outro_frame_data_bw_meta,
        ),
        (
            "9x16-wh",
            (cfg_height, cfg_width),
            intro_frame_data_bw_meta,
            outro_frame_data_bw_meta,
        ),
        (
            "9x16-bl",
            (cfg_height, cfg_width),
            intro_frame_data_bw_meta,
            outro_frame_data_bw_meta,
        ),
        (
            "8x9-wh",
            (cfg_width // 2, cfg_height),
            intro_frame_data_bw_meta,
            outro_frame_data_bw_meta,
        ),
    ]

    tasks: dict[str, dict[str, asyncio.Task[int]]] = {
        "inner": {},
        "intro": {},
        "outro": {},
    }
    subdir = base.joinpath("inner")
    subdir.mkdir(parents=True, exist_ok=True)
    for variant, (width, height), _, outro_meta in variants:
        for duration in durations:
            base_name = f"{variant}-{str(duration).replace('.', 'p')}"
            name = f"{base_name}.{suffix}"
            output = subdir.joinpath(name)
            if not output.is_file():
                tasks["inner"][name] = asyncio.create_task(
                    logo_graphic(
                        output,
                        SvgenConfig(project=intro_project),
                        variant,
                        fps,
                        width,
                        height,
                        frame_data=outro_meta,
                        raw=time_percent(
                            fps,
                            duration,
                            inner_linger_s=app.config_param(
                                "inner_linger_s", None
                            ),
                            reverse=True,
                        ),
                    )
                )

            if variant.startswith("16x9"):
                name = f"{base_name}-4k.{suffix}"
                output = subdir.joinpath(name)
                if not output.is_file():
                    tasks["inner"][name] = asyncio.create_task(
                        logo_graphic(
                            output,
                            SvgenConfig(project=intro_project),
                            variant,
                            fps,
                            width * 2,
                            height * 2,
                            frame_data=outro_meta,
                            raw=time_percent(
                                fps,
                                duration,
                                inner_linger_s=app.config_param(
                                    "inner_linger_s", None
                                ),
                                reverse=True,
                            ),
                        )
                    )

    await asyncio.gather(*tasks["inner"].values())

    subdir = base.joinpath("intro")
    subdir.mkdir(parents=True, exist_ok=True)
    for variant, (width, height), intro_meta, _ in variants:
        for duration in durations:
            duration *= 2
            base_name = f"{variant}-{str(duration).replace('.', 'p')}"
            name = f"{base_name}.{suffix}"
            output = subdir.joinpath(name)
            if not output.is_file():
                tasks["intro"][name] = asyncio.create_task(
                    logo_graphic(
                        output,
                        SvgenConfig(project=intro_project),
                        variant,
                        fps,
                        width,
                        height,
                        frame_data=intro_meta,
                        raw=time_percent(
                            fps,
                            duration,
                            intro_linger_s=app.config_param(
                                "intro_linger_s", None
                            ),
                        ),
                    )
                )

            if variant.startswith("16x9"):
                name = f"{base_name}-4k.{suffix}"
                output = subdir.joinpath(name)
                if not output.is_file():
                    tasks["intro"][name] = asyncio.create_task(
                        logo_graphic(
                            output,
                            SvgenConfig(project=intro_project),
                            variant,
                            fps,
                            width * 2,
                            height * 2,
                            frame_data=intro_meta,
                            raw=time_percent(
                                fps,
                                duration,
                                intro_linger_s=app.config_param(
                                    "intro_linger_s", None
                                ),
                            ),
                        )
                    )

    await asyncio.gather(*tasks["intro"].values())

    subdir = base.joinpath("outro")
    subdir.mkdir(parents=True, exist_ok=True)
    for variant, (width, height), _, outro_meta in variants:
        for duration in durations:
            duration *= 2
            base_name = f"{variant}-{str(duration).replace('.', 'p')}"
            name = f"{base_name}.{suffix}"
            output = subdir.joinpath(name)
            if not output.is_file():
                tasks["outro"][name] = asyncio.create_task(
                    logo_graphic(
                        output,
                        SvgenConfig(project=intro_project),
                        variant,
                        fps,
                        width,
                        height,
                        frame_data=outro_meta,
                        raw=time_percent(
                            fps,
                            duration,
                            outro_linger_s=app.config_param(
                                "outro_linger_s", None
                            ),
                        ),
                    )
                )

            if variant.startswith("16x9"):
                name = f"{base_name}-4k.{suffix}"
                output = subdir.joinpath(name)
                if not output.is_file():
                    tasks["outro"][name] = asyncio.create_task(
                        logo_graphic(
                            output,
                            SvgenConfig(project=intro_project),
                            variant,
                            fps,
                            width * 2,
                            height * 2,
                            frame_data=outro_meta,
                            raw=time_percent(
                                fps,
                                duration,
                                outro_linger_s=app.config_param(
                                    "outro_linger_s", None
                                ),
                            ),
                        )
                    )

    await asyncio.gather(*tasks["outro"].values())

    # Update frame count database.
    for subdir_str in ["intro", "inner", "outro"]:
        cache = FileCache(base.joinpath(subdir_str, "frame_counts.yaml"))
        async with cache.loaded_async() as data:
            for key, task in tasks[subdir_str].items():
                data[key] = task.result()

    return 0


async def generate_intro_outro(app: AppInfo) -> tuple[int, int]:
    """A developmental application."""

    fps = app.config_param("fps", 0, strict=True)

    intro_project = app.config_param("intro_project", "", strict=True)
    intro_duration = app.config_param("intro_duration_s", 0, strict=True)

    canvas_width = app.config_param("canvas_width", 0, strict=True)
    canvas_height = app.config_param("canvas_height", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    base = app_videos_path(app)

    # Always generate both variants so just verify they're the correct ones.
    variants = [
        ("16x9-circle", canvas_width, canvas_height),
        ("16x9-circle-yellow", canvas_width, canvas_height),
        ("8x9-circle", canvas_width // 2, canvas_height),
        ("8x9-circle-yellow", canvas_width // 2, canvas_height),
    ]
    intro_tasks = []
    outro_tasks = []
    for variant, width, height in variants:
        output = base.joinpath(f"intro-{variant}.{suffix}")
        if not output.is_file():
            intro_tasks.append(
                logo_graphic(
                    output,
                    SvgenConfig(project=intro_project),
                    variant,
                    fps,
                    width,
                    height,
                    frame_data=intro_frame_data_meta,
                    raw=time_percent(
                        fps,
                        intro_duration,
                        intro_linger_s=app.config_param(
                            "intro_linger_s", None
                        ),
                    ),
                )
            )

        output = base.joinpath(f"outro-{variant}.{suffix}")
        if not output.is_file():
            outro_tasks.append(
                logo_graphic(
                    output,
                    SvgenConfig(
                        project=app.config_param(
                            "outro_project", intro_project
                        )
                    ),
                    variant,
                    fps,
                    width,
                    height,
                    frame_data=outro_frame_data_meta,
                    raw=time_percent(
                        fps,
                        app.config_param("outro_duration_s", intro_duration),
                        outro_linger_s=app.config_param(
                            "outro_linger_s", None
                        ),
                    ),
                )
            )

    # only way to get the num frames currently
    assert intro_tasks
    assert outro_tasks

    return (await asyncio.gather(*intro_tasks))[0], (
        await asyncio.gather(*outro_tasks)
    )[0]


async def generate(app: AppInfo) -> int:
    """A developmental application."""

    fps = app.config_param("fps", 0, strict=True)
    intro_frames, outro_frames = await generate_intro_outro(app)
    app.logger.info(
        "Intro frames: %d (%ss), outro frames: %d (%ss)",
        intro_frames,
        intro_frames / fps,
        outro_frames,
        outro_frames / fps,
    )

    return 0


async def generate_all(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    config = SvgenConfig(project="guild")
    fps = app.config_param("fps", 0, strict=True)
    raw = time_percent(
        fps, app.config_param("intro_duration_s", 0, strict=True)
    )

    base = Path(app.config_param("asset_unix", "", strict=True)).joinpath(
        app.config_param("videos_subdir", "")
    )

    width = app.config_param("canvas_width", 0, strict=True)
    height = app.config_param("canvas_height", 0, strict=True)

    variants = ["16x9-circle", "16x9-circle-yellow"]
    suffix = app.config_param("animation_suffix", "", strict=True)

    # intros
    await asyncio.gather(
        *(
            logo_graphic(
                base.joinpath("svgen", f"intro-{variant}.{suffix}"),
                config,
                variant,
                fps,
                width,
                height,
                frame_data=intro_frame_data_meta,
                raw=raw,
            )
            for variant in variants
        )
    )

    # outros
    await asyncio.gather(
        *(
            logo_graphic(
                base.joinpath("svgen", f"outro-{variant}.{suffix}"),
                config,
                variant,
                fps,
                width,
                height,
                frame_data=outro_frame_data_meta,
                raw=raw,
            )
            for variant in variants
        )
    )

    return 0
