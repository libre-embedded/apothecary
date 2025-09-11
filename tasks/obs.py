"""
A module implementing OBS-related tasks.

https://github.com/obsproject/obs-websocket/
blob/master/docs/generated/protocol.md#enums
"""

# built-in
import asyncio
from contextlib import AsyncExitStack
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.io import ARBITER
from vcorelib.logging import log_time

# internal
from apothecary.gak.obs import (
    setup_dps_healer,
    setup_dps_scene,
    setup_healer_dps,
    setup_healer_scene,
)
from apothecary.generated.enums.obs_media_input_action import (
    ObsMediaInputAction,
)
from apothecary.generated.enums.obs_output_state import ObsOutputState
from apothecary.obs import (
    ObsWebsocketConnection,
    build_media_input_action,
    build_request,
    set_scene,
    sleep_frames,
)
from apothecary.obs.film import PAUSE, ObsFilm
from apothecary.video import DEFAULT_FPS

PLAY = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY
RESTART = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_RESTART


async def setup_scenes(app: AppInfo) -> int:  # pylint: disable=too-many-locals
    """A developmental application."""

    conn = app.single(kind=ObsWebsocketConnection)

    asset_prefix = app.config_param(
        "asset_prefix", "C:\\Users\\vaugh\\Videos\\"
    )
    subdir = app.config_param("asset_subdir", "")
    if subdir:
        asset_prefix += f"{subdir}\\"

    fps = app.config_param("fps", DEFAULT_FPS)

    async with AsyncExitStack() as stack:
        film = ObsFilm(stack, conn)
        await film.init()

        sources = []
        sources.extend(
            await setup_healer_scene(film, "Healer Full", asset_prefix)
        )
        sources.extend(await setup_dps_scene(film, "DPS Full", asset_prefix))
        sources.extend(await setup_healer_dps(film, "H/D", asset_prefix))
        sources.extend(await setup_dps_healer(film, "D/H", asset_prefix))

        # build_request(
        #     "OpenSourceProjector", {"sourceName": "Healer Full"}
        # )[1],

        output_started = asyncio.Event()
        output_stopped = asyncio.Event()

        def recording_state(_: str, data: dict[str, Any]) -> None:
            """Track recording state."""

            if (
                data["outputState"]
                == ObsOutputState.OBS_WEBSOCKET_OUTPUT_STARTED.name
            ):
                output_started.set()
                film.logger.info("Recording start detected.")

            elif (
                data["outputState"]
                == ObsOutputState.OBS_WEBSOCKET_OUTPUT_STOPPED.name
            ):
                output_stopped.set()
                film.logger.info("Recording stop detected.")

        conn.event_handler("RecordStateChanged", recording_state)

        transition_interval = 12 * fps
        startup_delay = 16 * fps
        scenes = ["DPS Full", "D/H", "Healer Full", "H/D"]

        # need to calculate this from source time
        rounds = 4

        transitions = []
        for _ in range(rounds):
            for scene in scenes:
                transitions.append(sleep_frames(transition_interval)[1])
                transitions.append(set_scene(scene)[1])

        with log_time(film.logger, "Issuing commands", reminder=True):
            await conn.batch(
                # Ensure everything is paused.
                sleep_frames(fps)[1],
                *(build_media_input_action(PAUSE, name=x)[1] for x in sources),
                # Set cursors to zero.
                sleep_frames(fps)[1],
                *(
                    build_request(
                        "SetMediaInputCursor",
                        {"inputName": x, "mediaCursor": 0},
                    )[1]
                    for x in sources
                ),
                # Set starting scene.
                sleep_frames(fps)[1],
                set_scene(scenes[-1])[1],
                # Play sources.
                sleep_frames(fps)[1],
                *(build_media_input_action(PLAY, name=x)[1] for x in sources),
                # Startup delay then record, transitions and stop record.
                sleep_frames(startup_delay)[1],
                build_request("StartRecord")[1],
                *transitions,
                build_request("StopRecord")[1],
            )

        with log_time(film.logger, "Recording start", reminder=True):
            await output_started.wait()
        with log_time(film.logger, "Recording end", reminder=True):
            await output_stopped.wait()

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
