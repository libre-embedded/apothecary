"""
A module implementing an OBS-film interface.
"""

# built-in
from contextlib import AsyncExitStack, asynccontextmanager
from enum import StrEnum
from typing import Any, AsyncIterator, Iterable, Optional

# third-party
from vcorelib.logging import LoggerMixin

# internal
from apothecary.generated.enums.obs_media_input_action import (
    ObsMediaInputAction,
)
from apothecary.obs import (
    ObsWebsocketConnection,
    build_media_input_action,
    build_request,
    set_scene,
    sleep_frames,
)

PLAY = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PLAY
STOP = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_STOP
PAUSE = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_PAUSE
RESTART = ObsMediaInputAction.OBS_WEBSOCKET_MEDIA_INPUT_ACTION_RESTART


class AudioMonitorType(StrEnum):
    """An enumeration for audio monitoring type."""

    NONE = "OBS_MONITORING_TYPE_NONE"
    MONITOR_ONLY = "OBS_MONITORING_TYPE_MONITOR_ONLY"
    MONITOR_AND_OUTPUT = "OBS_MONITORING_TYPE_MONITOR_AND_OUTPUT"


class ObsFilm(LoggerMixin):
    """An interface for producing films with OBS."""

    def __init__(
        self, stack: AsyncExitStack, conn: ObsWebsocketConnection
    ) -> None:
        """Initialize this instance."""

        super().__init__()

        self.stack = stack
        self.conn = conn
        self.scenes: dict[str, dict[str, Any]] = {}
        self.active_transition: bool = False

        self.program_scene: Optional[str] = None
        self.preview_scene: Optional[str] = None
        self.input_kinds: list[str] = []
        self.input_kind_settings: dict[str, dict[str, Any]] = {}
        self.source_filter_kinds: list[str] = []
        self.source_filter_settings: dict[str, dict[str, Any]] = {}
        self.video_settings: dict[str, Any] = {}
        self.output_settings: dict[str, Any] = {}
        self.transition_kinds: list[str] = []

    async def get_video_settings(self, log: bool = True) -> dict[str, Any]:
        """Query for latest video settings information."""

        self.video_settings.update(
            await self.conn.obs_request("GetVideoSettings")
        )
        if log:
            self.logger.info("Video settings: %s.", self.video_settings)
        return self.video_settings

    async def init(self) -> None:
        """Async initialization."""

        await self.get_video_settings()

        for output in (await self.conn.obs_request("GetOutputList"))[
            "outputs"
        ]:
            self.output_settings[output["outputName"]] = (
                await self.conn.obs_request(
                    "GetOutputSettings",
                    data={"outputName": output["outputName"]},
                )
            )["outputSettings"]
        self.logger.info("Output settings: %s.", self.output_settings)

        self.transition_kinds = (
            await self.conn.obs_request("GetTransitionKindList")
        )["transitionKinds"]

        self.input_kinds = (await self.conn.obs_request("GetInputKindList"))[
            "inputKinds"
        ]
        for kind in self.input_kinds:
            self.input_kind_settings[kind] = (
                await self.conn.obs_request(
                    "GetInputDefaultSettings", data={"inputKind": kind}
                )
            )["defaultInputSettings"]

        self.source_filter_kinds = (
            await self.conn.obs_request("GetSourceFilterKindList")
        )["sourceFilterKinds"]
        for kind in self.source_filter_kinds:
            self.source_filter_settings[kind] = (
                await self.conn.obs_request(
                    "GetSourceFilterDefaultSettings", data={"filterKind": kind}
                )
            )["defaultFilterSettings"]

        for scene in (await self.conn.obs_request("GetSceneList"))["scenes"]:
            data: dict[str, Any] = {}

            for item in (
                await self.conn.obs_request(
                    "GetSceneItemList", data={"sceneName": scene["sceneName"]}
                )
            )["sceneItems"]:
                data[item["sourceName"]] = item

            self.scenes[scene["sceneName"]] = data

        def scene_changed(_: str, data: dict[str, Any]) -> None:
            """Track scene changes."""
            self.program_scene = data["sceneName"]
            self.logger.info(
                "Current program scene is '%s'.", self.program_scene
            )

        data = await self.conn.obs_request("GetCurrentProgramScene")
        if "sceneName" in data:
            scene_changed("", data)

        self.conn.event_handler("CurrentProgramSceneChanged", scene_changed)

        def scene_removed(_: str, data: dict[str, Any]) -> None:
            """Track scene removal."""

            if data["sceneName"] in self.scenes:
                del self.scenes[data["sceneName"]]
                self.logger.info("Scene '%s' was removed.", data["sceneName"])

        self.conn.event_handler("SceneRemoved", scene_removed)

        def transition_started(_: str, data: dict[str, Any]) -> None:
            """Track transition starts."""
            self.active_transition = True
            self.logger.info(
                "'%s' transition started.", data["transitionName"]
            )

        self.conn.event_handler("SceneTransitionStarted", transition_started)

        def transition_ended(_: str, data: dict[str, Any]) -> None:
            """Track transition ends."""
            self.active_transition = False
            self.logger.info("'%s' transition ended.", data["transitionName"])

        self.conn.event_handler("SceneTransitionEnded", transition_ended)

        data = await self.conn.obs_request("GetCurrentPreviewScene")
        if "sceneName" in data:
            self.preview_scene = data["sceneName"]
            self.logger.info(
                "Current preview scene is '%s'.", self.preview_scene
            )

    @asynccontextmanager
    async def scene_added(self, name: str) -> AsyncIterator[None]:
        """Create an ephemeral scene."""

        data = {"sceneName": name}

        if name not in self.scenes:
            self.scenes[name] = {}
            await self.conn.obs_request("CreateScene", data=data)

        try:
            yield
        finally:
            if not self.conn.disabled and name in self.scenes:
                await self.conn.obs_request("RemoveScene", data=data)

    async def switch_to_scene(self, name: str) -> None:
        """Switch to a scene by name."""

        assert name in self.scenes, name
        await self.conn.obs_request(
            "SetCurrentProgramScene", data={"sceneName": name}
        )

    async def create_source_filter(
        self,
        name: str,
        kind: str,
        source: str = None,
        settings: dict[str, Any] = None,
        **kwargs,
    ) -> None:
        """Create a filter for a source."""

        assert kind in self.source_filter_kinds, kind

        filter_settings = self.source_filter_settings[kind].copy()
        filter_settings.update({**kwargs})
        if settings:
            filter_settings.update(settings)

        data = {
            "filterName": name,
            "filterKind": kind,
            "filterSettings": filter_settings,
        }
        if source:
            data["sourceName"] = source

        self.logger.info("Creating filter: %s.", data)
        await self.conn.obs_request("CreateSourceFilter", data=data)

    async def set_transform(
        self,
        item_id: int,
        scene: str = None,
        transform: dict[str, Any] = None,
        lock: bool = False,
        **kwargs,
    ) -> None:
        """Set transform data for an input."""

        if transform is None:
            transform = {}
        transform.update({**kwargs})

        data = {"sceneItemId": item_id, "sceneItemTransform": transform}
        if scene:
            data["sceneName"] = scene

        await self.conn.obs_request("SetSceneItemTransform", data=data)

        if lock:
            await self.lock_input(item_id, scene=scene)

    async def get_transform(
        self, item_id: int, scene: str = None
    ) -> dict[str, Any]:
        """Get transform data."""

        data: dict[str, Any] = {"sceneItemId": item_id}
        if scene:
            data["sceneName"] = scene

        return (  # type: ignore
            await self.conn.obs_request("GetSceneItemTransform", data=data)
        )["sceneItemTransform"]

    async def lock_input(
        self, item_id: int, state: bool = True, scene: str = None
    ) -> None:
        """Set the lock state for an input."""

        data: dict[str, Any] = {
            "sceneItemId": item_id,
            "sceneItemLocked": state,
        }
        if scene:
            data["sceneName"] = scene

        await self.conn.obs_request("SetSceneItemLocked", data=data)

    async def set_input_tracks(
        self, name: str, tracks: Iterable[int]
    ) -> dict[str, Any]:
        """Set audio tracks for an input."""

        data = {str(x + 1): False for x in range(6)}
        for track in tracks:
            assert str(track) in data, track
            data[str(track)] = True
        return await self.conn.obs_request(
            "SetInputAudioTracks",
            data={"inputName": name, "inputAudioTracks": data},
        )

    async def create_input(  # pylint: disable=too-many-locals
        self,
        name: str,
        kind: str,
        scene: str = None,
        enabled: bool = True,
        settings: dict[str, Any] = None,
        lock: bool = False,
        pause: bool = False,
        stop: bool = False,
        mute: bool = False,
        balance: float = None,
        volume: float = None,
        tracks: Iterable[int] = None,
        sync_offset_ms: int = None,
        monitor: AudioMonitorType = AudioMonitorType.NONE,
        **kwargs,
    ) -> tuple[str, int]:
        """Create an input."""

        assert scene in self.scenes, (scene, name, kind)
        assert name not in self.scenes[scene], (scene, name, kind)
        assert kind in self.input_kinds, (scene, name, kind, self.input_kinds)

        settings = self.input_kind_settings[kind].copy()
        settings.update({**kwargs})
        if settings:
            settings.update(settings)

        data = {
            "inputName": name,
            "inputKind": kind,
            "sceneItemEnabled": enabled,
            "inputSettings": settings,
        }
        if scene:
            data["sceneName"] = scene

        self.logger.info("Creating input: %s.", data)
        result = await self.conn.obs_request("CreateInput", data=data)

        uuid, item_id = result["inputUuid"], result["sceneItemId"]

        if pause:
            await self.conn.trigger_media_input_action(PAUSE, name=name)
        if stop:
            await self.conn.trigger_media_input_action(STOP, name=name)
        if mute:
            await self.conn.obs_request(
                "ToggleInputMute", data={"inputName": name}
            )
        if tracks is not None:
            await self.set_input_tracks(name, tracks)

        if balance is not None and 1.0 >= balance >= 0.0:
            await self.conn.obs_request(
                "SetInputAudioBalance",
                data={"inputName": name, "inputAudioBalance": balance},
            )

        if volume is not None:
            await self.conn.obs_request(
                "SetInputVolume",
                data={"inputName": name, "inputVolumeMul": volume},
            )

        if monitor != AudioMonitorType.NONE:
            await self.conn.obs_request(
                "SetInputAudioMonitorType",
                data={"inputName": name, "monitorType": str(monitor)},
            )

        if sync_offset_ms is not None:
            await self.conn.obs_request(
                "SetInputAudioSyncOffset",
                data={
                    "inputName": name,
                    "inputAudioSyncOffset": sync_offset_ms,
                },
            )

        if lock:
            await self.lock_input(item_id, scene=scene)

        return uuid, item_id

    async def set_current_transition(self, name: str = "Cut") -> None:
        """Set the current scene's transition."""

        await self.conn.obs_request(
            "SetCurrentSceneTransition", data={"transitionName": name}
        )

    async def add_scene(
        self, name: str, transition_duration: int = None, switch: bool = False
    ) -> None:
        """Add a scene for this film."""

        await self.stack.enter_async_context(self.scene_added(name))

        if transition_duration:
            await self.conn.obs_request(
                "SetCurrentSceneTransitionDuration",
                data={"transitionDuration": transition_duration},
            )

        if switch:
            await self.switch_to_scene(name)

    async def pause_and_cursor(
        self,
        inter_phase_delay: int,
        *sources: str,
        cursor: int = 0,
    ) -> None:
        """Pause all sources and set cursor."""

        with self.log_time("Syncing sources", reminder=True):
            await self.conn.batch(
                sleep_frames(inter_phase_delay)[1],
                # Ensure everything is paused.
                *(build_media_input_action(PAUSE, name=x)[1] for x in sources),
                sleep_frames(inter_phase_delay)[1],
                # Set cursors to zero.
                *(
                    build_request(
                        "SetMediaInputCursor",
                        {"inputName": x, "mediaCursor": cursor},
                    )[1]
                    for x in sources
                ),
            )

    async def record(
        self,
        sources: list[str],
        initial_scene: str,
        transitions: list[dict[str, Any]],
        startup_delay: int,
        inter_phase_delay: int,
    ) -> None:
        """Record a film."""

        await self.pause_and_cursor(inter_phase_delay, *sources)

        with self.log_time("Issuing commands", reminder=True):
            await self.conn.batch(
                # disable preview
                # Set starting scene.
                sleep_frames(inter_phase_delay)[1],
                set_scene(initial_scene)[1],
                # Play sources.
                sleep_frames(inter_phase_delay)[1],
                *(build_media_input_action(PLAY, name=x)[1] for x in sources),
                # Startup delay then record, transitions and stop record.
                sleep_frames(startup_delay)[1],
                build_request("StartRecord")[1],
                # un-pause intro source
                *transitions,
                build_request("GetStats")[1],
                build_request("GetRecordStatus")[1],
                build_request("StopRecord")[1],
            )
            self.conn.log_stats()
