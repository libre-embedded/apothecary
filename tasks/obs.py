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
from apothecary.obs import ObsWebsocketConnection, build_media_input_action


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    conn = app.single(kind=ObsWebsocketConnection)

    # await conn.trigger_media_input_action(
    #     ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE,
    #     name="mw demo footage",
    # )

    # OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY
    action = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE

    result = await conn.batch(
        [
            build_media_input_action(action, name="mw demo footage")[1],
            build_media_input_action(action, name="aff demo footage")[1],
        ]
    )
    print(result)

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
