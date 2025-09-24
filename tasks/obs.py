"""
A module implementing OBS-related tasks.

https://github.com/obsproject/obs-websocket/
blob/master/docs/generated/protocol.md#enums
"""

# built-in
import asyncio
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Any, AsyncIterator

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.io import ARBITER

# internal
from apothecary.gak.obs import (
    BORDER_PX,
    setup_dps_healer,
    setup_dps_scene,
    setup_healer_dps,
    setup_healer_scene,
)
from apothecary.obs import (
    ObsWebsocketConnection,
    build_media_input_action,
    build_request,
    set_scene,
    sleep_frames,
)
from apothecary.obs.film import PAUSE, PLAY, RESTART, AudioMonitorType, ObsFilm
from apothecary.video import DEFAULT_FPS
from tasks.intro import app_videos_path, generate_intro_outro


@asynccontextmanager
async def obs_film(
    app: AppInfo,
) -> AsyncIterator[tuple[ObsFilm, str]]:
    """Create an OBS film instance as a managed context."""

    conn = app.single(kind=ObsWebsocketConnection)

    asset_prefix = app.config_param("asset_prefix", "", strict=True)
    subdir = app.config_param("asset_subdir", "")
    if subdir:
        asset_prefix += f"{subdir}\\"

    # fps = app.config_param("fps", DEFAULT_FPS)

    async with AsyncExitStack() as stack:
        film = ObsFilm(stack, conn)
        await film.init()

        yield film, asset_prefix


SCENES = {
    "Healer Full": setup_healer_scene,
    "DPS Full": setup_dps_scene,
    "H/D": setup_healer_dps,
    "D/H": setup_dps_healer,
}


async def info(app: AppInfo) -> int:
    """Get OBS instance information."""

    async with obs_film(app) as (film, _):
        app.logger.info(film.input_kind_settings["ffmpeg_source"])
        app.logger.info("------------------------------------------------")

    return 0


async def add_music_logo_sources(
    film: ObsFilm, app: AppInfo, music: str, asset_prefix: str, suffix: str
) -> list[str]:
    """Add sources for animated music logos."""

    intro_sources = []

    path = app_videos_path(app).joinpath(music)
    base = path.with_suffix("")
    # note: below assumes all animations are generated
    assert path.is_file(), path
    for name in SCENES:
        prefix = f"{asset_prefix}{base.name}"

        # might not be necessary
        # await film.switch_to_scene(name)

        # Add music logos.
        source = f"{name} Music Logo"
        if name == "Healer Full":
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-circle-white.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=BORDER_PX,
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
        elif name == "DPS Full":
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-circle-black.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=BORDER_PX,
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
        elif name == "H/D":
            source = f"{name} Music Logo Left"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-left-circle-white.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=(1920 // 2) - (256 + BORDER_PX),
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
            source = f"{name} Music Logo Right"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-right-circle-black.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=(1920 // 2 + BORDER_PX),
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
        elif name == "D/H":
            source = f"{name} Music Logo Left"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-left-circle-black.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=(1920 // 2) - (256 + BORDER_PX),
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)
            source = f"{name} Music Logo Right"
            _, item_id = await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{prefix}-logo-right-circle-white.{suffix}",
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            await film.set_transform(
                item_id,
                scene=name,
                positionX=(1920 // 2 + BORDER_PX),
                positionY=BORDER_PX,
                lock=True,
            )
            intro_sources.append(source)

        source = f"{name} Music"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=name,
            local_file=f"{asset_prefix}{path.name}",
            lock=True,
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            tracks=[1, 2],
            monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
        )
        intro_sources.append(source)

        # Add border webm if found.
        border = path.with_suffix(f".{suffix}")
        if border.is_file():
            source = f"{name} Outer Border"
            await film.create_input(
                source,
                "ffmpeg_source",
                scene=name,
                local_file=f"{asset_prefix}{border.name}",
                lock=True,
                restart_on_activate=False,
                pause=True,
                hw_decode=True,
                tracks=[],
            )
            intro_sources.append(source)
        else:
            app.logger.info(
                "File '%s' not found, not adding animated borders.",
                border,
            )

    return intro_sources


# pylint: disable=too-many-locals,too-many-statements,too-many-branches
async def prod(
    app: AppInfo,
) -> int:
    """An application for producing OBS films."""

    intro_frames = app.config_param("intro_frames", 0)
    outro_frames = app.config_param("outro_frames", 0)
    if not intro_frames or not outro_frames:
        intro_frames, outro_frames = await generate_intro_outro(app)

    fps = app.config_param("fps", 0, strict=True)
    suffix = app.config_param("animation_suffix", "", strict=True)

    app.logger.info(
        "Using intro frames: %d (%.1fs), outro frames: %d (%.1fs).",
        intro_frames,
        intro_frames / fps,
        outro_frames,
        outro_frames / fps,
    )

    async with obs_film(app) as (film, asset_prefix):
        # Set up scenes and sources.
        sources = []
        for name, method in SCENES.items():
            sources.extend(
                await method(  # type: ignore
                    film,
                    name,
                    asset_prefix,
                )
            )

        # Select initial scene.
        intro_scene = app.config_param("intro_scene", "", strict=True)
        outro_scene = app.config_param("outro_scene", "", strict=True)

        intro_sources = []

        # Handle music sources.
        music = app.config_param("music", "")
        if music:
            intro_sources.extend(
                await add_music_logo_sources(
                    film, app, music, asset_prefix, suffix
                )
            )

        source = "Intro Animation"
        await film.create_input(
            source,
            "ffmpeg_source",
            scene=intro_scene,
            local_file=f"{asset_prefix}intro.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )
        intro_sources.append(source)

        outro_source = "Outro Animation"
        await film.create_input(
            outro_source,
            "ffmpeg_source",
            scene=outro_scene,
            local_file=f"{asset_prefix}outro.{suffix}",
            restart_on_activate=False,
            pause=True,
            hw_decode=True,
            mute=True,
            lock=True,
            tracks=[],
        )

        # Add overlay.
        actions = []
        overlay_sources = []
        if app.config_param("overlay", False):
            for name, method in SCENES.items():
                source = f"{name} Overlay"
                await film.create_input(
                    source,
                    "ffmpeg_source",
                    scene=name,
                    local_file=f"{asset_prefix}overlay.{suffix}",
                    restart_on_activate=False,
                    pause=True,
                    hw_decode=True,
                    lock=True,
                    tracks=[],
                )
                overlay_sources.append(source)
                actions.append(build_media_input_action(PLAY, name=source)[1])

        # Pause and set cursor only when all sources are added.
        await film.pause_and_cursor(
            fps, *sources, *intro_sources, outro_source, *overlay_sources
        )

        action_time = 0.0
        for action in app.config_param("actions", [0, ""], strict=True):
            if isinstance(action, str):
                actions.append(set_scene(action)[1])
            else:
                action_time += action  # type: ignore
                actions.append(
                    sleep_frames(
                        round(action * fps),  # type: ignore
                    )[1]
                )

        # Handle adding final sleep timing.
        expected_action_time = app.config_param("action_time_s", 0)
        if expected_action_time:
            remaining = expected_action_time - action_time
            assert remaining >= 0, (
                remaining,
                expected_action_time,
                action_time,
            )
            if remaining:
                frames = round(remaining * fps)
                assert frames < 10000, frames
                actions.append(sleep_frames(frames)[1])
                app.logger.info(
                    "Added %.1fs (%d) sleep to end of film.", remaining, frames
                )

        inter = round(app.config_param("inter_s", 0, strict=True) * fps)
        pre_record = [
            # disable preview
            # Set starting scene.
            sleep_frames(inter)[1],
            set_scene(intro_scene)[1],
            # Play sources.
            sleep_frames(inter)[1],
            *(build_media_input_action(PLAY, name=x)[1] for x in sources),
            # Startup delay then record + intro, transitions and stop
            # record.
            sleep_frames(
                round(app.config_param("startup_s", 0, strict=True) * fps)
            )[1],
            *(
                build_media_input_action(PLAY, name=x)[1]
                for x in intro_sources
            ),
        ]

        # Open source projectors (make this config-driven.)
        index: int
        for index, source in app.config_param("source_projectors", {}).items():
            await film.conn.obs_request(
                "OpenSourceProjector",
                data={"sourceName": source, "monitorIndex": int(index)},
            )

        if app.config_param("init_only", False):
            app.logger.info(
                "Detected 'init_only' - running pre-record sequence."
            )
            await film.conn.batch(*pre_record)

            app.logger.info("Waiting for cancel.")
            while not app.stop.is_set() and not film.conn.disabled:
                await asyncio.gather(film.conn.poll(), asyncio.sleep(0.1))
        else:
            await film.conn.batch(
                *pre_record,
                build_request("StartRecord")[1],
                sleep_frames(intro_frames)[1],
                *actions,
                # Outro then stop record.
                set_scene(outro_scene)[1],
                build_media_input_action(PLAY, name=outro_source)[1],
                sleep_frames(outro_frames)[1],
                build_request("GetStats")[1],
                build_request("GetRecordStatus")[1],
                build_request("StopRecord")[1],
                sleep_frames(inter)[1],
            )
            film.conn.log_stats()

    app.logger.info(
        "(reminder) Used intro frames: %d (%.1fs), outro frames: %d (%.1fs).",
        intro_frames,
        intro_frames / fps,
        outro_frames,
        outro_frames / fps,
    )

    return 0


async def setup_scenes(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    async with obs_film(app) as (film, asset_prefix):
        # Set up scenes and sources.
        sources = []
        for name, method in SCENES.items():
            sources.extend(
                await method(  # type: ignore
                    film,
                    name,
                    asset_prefix,
                )
            )

        # Set scene order and create transitions.
        scenes = ["DPS Full", "D/H", "Healer Full", "H/D"]
        transitions = []
        fps = app.config_param("fps", DEFAULT_FPS)
        for _ in range(2):
            for scene in scenes:
                transitions.append(sleep_frames(12 * fps)[1])
                transitions.append(set_scene(scene)[1])

        await film.record(sources, scenes[-1], transitions, 16 * fps, fps)

    return 0


async def play_demo(app: AppInfo) -> int:
    """A developmental application."""

    conn = app.single(kind=ObsWebsocketConnection)

    sources = [
        # "mw demo footage",
        # "healer logo vid",
        # "aff demo footage",
        # "dps logo vid",
        "DPS Logo Audio",
        "Healer Logo Audio",
        "DPS Video",
        "Healer Video",
    ]

    await conn.batch(
        # *(build_media_input_action(PLAY, name=x)[1] for x in sources),
        # *(build_media_input_action(PAUSE, name=x)[1] for x in sources),
        # *(build_media_input_action(STOP, name=x)[1] for x in sources),
        *(build_media_input_action(RESTART, name=x)[1] for x in sources),
    )

    return 0


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    conn = app.single(kind=ObsWebsocketConnection)

    # await conn.trigger_media_input_action(
    #     ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE,
    #     name="mw demo footage",
    # )

    # OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY
    # action = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE

    await conn.batch(
        build_request(
            "SetMediaInputCursor",
            {"inputName": "Left Source", "mediaCursor": 16000},
        )[1],
        build_request(
            "SetMediaInputCursor",
            {"inputName": "Right Source", "mediaCursor": 16000},
        )[1],
    )
    # await conn.batch(
    #     build_media_input_action(PLAY, name="Left Source")[1],
    #     # build_media_input_action(PLAY, name="Right Source")[1],
    #     # sleep one frame
    #     build_request("Sleep", {"sleepFrames": 0})[1],
    #     build_media_input_action(PAUSE, name="Left Source")[1],
    #     # build_media_input_action(PAUSE, name="Right Source")[1],
    # )

    # abstract to a request builder interface
    await conn.batch(
        build_media_input_action(PLAY, name="Left Source")[1],
        build_media_input_action(PLAY, name="Right Source")[1],
        sleep_frames(41)[1],
        build_media_input_action(PAUSE, name="Left Source")[1],
        build_media_input_action(PAUSE, name="Right Source")[1],
    )
    # print where it thinks the cursor is, check if its landing on different
    # times / frames (seems to be)

    while not app.stop.is_set() and not conn.disabled:
        await asyncio.sleep(0.1)

    # result = await conn.batch(
    #     build_media_input_action(action, name="Left Source")[1],
    #     build_media_input_action(action, name="Right Source")[1],
    # )
    # print(result)

    # while not app.stop.is_set() and not conn.disabled:
    #     await asyncio.sleep(0.1)

    return 0


async def obs_requests(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    conn = app.single(kind=ObsWebsocketConnection)

    async with AsyncExitStack() as stack:
        film = ObsFilm(stack, conn)
        await film.init()

        while not app.stop.is_set() and not conn.disabled:
            await conn.poll()
            await asyncio.sleep(0.1)

    return 0


async def update_protocol(app: AppInfo) -> int:
    """A network application that doesn't do anything."""

    del app

    # Decode protocol data.
    data: dict[str, Any] = ARBITER.decode(
        "../../obsproject/obs-websocket/docs/generated/protocol.json",
        require_success=True,
    ).data

    enum_data: dict[str, Any] = {}

    for enum in data["enums"]:
        mapping: dict[str, Any] = {}
        auto = 1
        for item in enum["enumIdentifiers"]:
            name = item["enumIdentifier"]
            description = item["description"]
            value = auto
            if name != item["enumValue"]:
                value = eval(  # pylint: disable=eval-used
                    str(item["enumValue"]),
                    {},
                    {key: value["value"] for key, value in mapping.items()},
                )
                description += f" ({item['enumValue']})"
            else:
                auto += 1

            mapping[name] = {"value": value, "description": description}

        enum_data[enum["enumType"]] = {"enum": mapping}

    ARBITER.encode("local/ifgen/obs.yaml", {"enums": enum_data})

    return 0
