"""
A module implementing OBS-related tasks.

https://github.com/obsproject/obs-websocket/
blob/master/docs/generated/protocol.md#enums
"""

# built-in
import asyncio
from typing import Any

# third-party
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.io import ARBITER

# internal
from apothecary.generated.enums.obs_media_input_action import (
    ObsMediaInputAction,
)
from apothecary.obs import (
    ObsWebsocketConnection,
    build_media_input_action,
    build_request,
    sleep_frames,
)

PLAY = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY
PAUSE = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE
STOP = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_STOP
RESTART = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_RESTART


async def setup_scenes(app: AppInfo) -> int:
    """A developmental application."""

    conn = app.single(kind=ObsWebsocketConnection)
    print(conn)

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
