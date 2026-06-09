"""
A module implementing a WebSocket interface to OBS.

https://github.com/obsproject/obs-websocket (see docs/generated/protocol.md)
"""

# built-in
from argparse import Namespace
import asyncio
from json import dumps, loads
import logging
from typing import Any, Callable, Iterator, Optional
from uuid import uuid4

# third-party
from runtimepy.channel import AnyChannel
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.mixins.async_command import AsyncCommandProcessingMixin
from runtimepy.net.arbiter.websocket import WebsocketConnectionFactory
from runtimepy.net.websocket import WebsocketConnection
from vcorelib.dict import GenericStrDict
from vcorelib.io.bus import BUS
from vcorelib.names import to_snake

# internal
from apothecary.generated.enums.obs_media_input_action import (
    ObsMediaInputAction,
)
from apothecary.generated.enums.request_batch_execution_type import (
    RequestBatchExecutionType,
)
from apothecary.generated.enums.request_status import RequestStatus
from apothecary.generated.enums.web_socket_op_code import WebSocketOpCode

DEFAULT_EXC = RequestBatchExecutionType.SERIALFRAME
ObsAction = dict[str, Any]
ObsActions = list[ObsAction]


def build_request(
    kind: str, data: dict[str, Any] = None
) -> tuple[str, ObsAction]:
    """Build a request message payload."""

    msg: dict[str, Any] = {"requestType": kind}
    ident = str(uuid4())
    msg["requestId"] = ident
    if data:
        msg["requestData"] = data

    return ident, msg


MAX_SLEEP_FRAMES = 10000


def sleep_frames(count: int = 1) -> tuple[str, ObsAction]:
    """Build a request to sleep for some number of frames."""
    assert count <= MAX_SLEEP_FRAMES, count
    return build_request("Sleep", {"sleepFrames": count})


def fsleep(count: int) -> Iterator[ObsAction]:
    """Add sleep actions."""

    if count:
        while count:
            actual = min(count, 10000)
            yield sleep_frames(actual)[1]
            count -= actual


def set_scene(name: str) -> tuple[str, ObsAction]:
    """Set the current scene."""
    return build_request("SetCurrentProgramScene", data={"sceneName": name})


def build_media_input_action(
    action: ObsMediaInputAction, name: str = None, uuid: str = None
) -> tuple[str, ObsAction]:
    """Build a media input-action request."""

    data = {"mediaAction": action.name}
    if name:
        data["inputName"] = name
    if uuid:
        data["inputUuid"] = uuid
    return build_request("TriggerMediaInputAction", data=data)


EventHandler = Callable[[str, dict[str, Any]], None]
OBS_STATS = [
    ("cpu_usage", "double"),
    ("memory_usage", "double"),
    ("available_disk_space", "double"),
    ("active_fps", "double"),
    ("average_frame_render_time", "double"),
    ("render_skipped_frames", "uint32"),
    ("render_total_frames", "uint32"),
    ("output_skipped_frames", "uint32"),
    ("output_total_frames", "uint32"),
    ("web_socket_session_incoming_messages", "uint32"),
    ("web_socket_session_outgoing_messages", "uint32"),
]


class ObsWebsocketConnection(WebsocketConnection, AsyncCommandProcessingMixin):
    """A WebSocket interface for OBS."""

    default_auto_restart = True
    identified: asyncio.Event
    request_events: dict[str, asyncio.Event]
    request_data: dict[str, tuple[dict[str, Any], dict[str, Any]]]
    batch_data: dict[str, list[dict[str, Any]]]
    runtime_initialized: bool

    obs_data: dict[str, Any]

    ignore_stop_sig = True

    @staticmethod
    def register_handler(
        conn: "ObsWebsocketConnection", key: str = "obs"
    ) -> None:
        """Register the OBS command handler for this connection."""

        async def obs_handler(payload: GenericStrDict) -> None:
            """Handle a bus message."""

            if payload.get("toggle_record"):
                await conn.obs_request("ToggleRecord")

        BUS.register_ro(key, obs_handler)

    def init(self) -> None:
        """Initialize this instance."""

        super().init()

        self.identified = asyncio.Event()
        self.request_events = {}
        self.request_data = {}
        self.batch_data = {}
        self.obs_data = {}
        self.channels: dict[str, AnyChannel] = {}
        self.event_handlers: dict[str, EventHandler] = {}
        self.runtime_initialized = False

        # From GetStats message.
        with self.env.names_pushed("stats"):
            for name, kind in OBS_STATS:
                self.channels[name] = self.env.channel(name, kind)[0]

        # From GetRecordStatus message.
        for name in ["output_active", "output_paused"]:
            self.channels[name] = self.env.channel(name, "bool")[0]
        for name in ["output_duration", "output_bytes"]:
            self.channels[name] = self.env.channel(name, "double")[0]

    async def async_init(self) -> bool:
        """A runtime initialization routine."""

        await self.identified.wait()

        self.obs_data.update(await self.obs_request("GetVersion"))

        async def dump_info(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Dump information."""

            self.logger.info(
                "GetVersion: obsVersion=%s, obsWebSocketVersion=%s, "
                "rpcVersion=%d, platform=%s, platformDescription='%s'",
                self.obs_data["obsVersion"],
                self.obs_data["obsWebSocketVersion"],
                self.obs_data["rpcVersion"],
                self.obs_data["platform"],
                self.obs_data["platformDescription"],
            )
            self.logger.info(
                "OBS requests: %s.",
                ", ".join(self.obs_data["availableRequests"]),
            )
            self.logger.info(
                "OBS image formats: %s.",
                ", ".join(self.obs_data["supportedImageFormats"]),
            )

        await dump_info(Namespace(), None)

        if self.runtime_initialized:
            return True
        self.runtime_initialized = True

        async def start_recording(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Start recording."""
            await self.start_recording()

        async def stop_recording(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Stop recording."""
            await self.stop_recording()

        async def poll(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Poll stats."""
            await self.poll()

        self._setup_async_commands(
            dump_info, start_recording, stop_recording, poll
        )

        ObsWebsocketConnection.register_handler(self)

        return True

    async def poll(self) -> None:
        """Poll statistics for this connection."""

        await self.batch(
            build_request("GetStats")[1], build_request("GetRecordStatus")[1]
        )

    def log_stats(self) -> None:
        """Log statistics for this connection."""
        for name, _ in OBS_STATS:
            self.logger.info("%s=%s", name, self.env.value(f"stats.{name}"))

    async def start_recording(self) -> bool:
        """Attempt to start recording."""

        await self.obs_request("StartRecord")

        # return true if recording gets started
        return False

    async def stop_recording(self) -> bool:
        """Attempt to stop recording."""

        await self.obs_request("StopRecord")

        # return true if recording gets stopped
        return False

    def disable_extra(self) -> None:
        """Additional tasks to perform when disabling."""

    def obs_send(self, op: WebSocketOpCode, data: dict[str, Any]) -> None:
        """Send a message to OBS."""
        self.send_text(dumps({"op": op, "d": data}))

    async def batch(
        self,
        *requests: dict[str, Any],
        halt_on_failure: bool = False,
        execution_type: RequestBatchExecutionType = DEFAULT_EXC,
    ) -> list[dict[str, Any]]:
        """Send a request to OBS."""

        msg: dict[str, Any] = {
            "haltOnFailure": halt_on_failure,
            "executionType": execution_type,
            "requests": requests,
        }

        ident = str(uuid4())
        msg["requestId"] = ident

        event = asyncio.Event()
        self.request_events[ident] = event

        self.obs_send(WebSocketOpCode.REQUESTBATCH, msg)

        await self.request_events[ident].wait()
        result = self.batch_data[ident]
        del self.request_events[ident]
        del self.batch_data[ident]

        return result

    async def obs_request(
        self, kind: str, data: dict[str, Any] = None
    ) -> dict[str, Any]:
        """Send a request to OBS."""

        ident, msg = build_request(kind, data=data)

        event = asyncio.Event()
        self.request_events[ident] = event

        self.obs_send(WebSocketOpCode.REQUEST, msg)

        await self.request_events[ident].wait()
        result = self.request_data[ident]

        # Log request failures.
        if not result[0]["result"]:
            self.logger.error(
                "%s: %s",
                RequestStatus(result[0]["code"]).name,
                result[0].get("comment", "(no comment)"),
            )

        del self.request_events[ident]
        del self.request_data[ident]

        return result[1]

    async def trigger_media_input_action(
        self, action: ObsMediaInputAction, name: str = None, uuid: str = None
    ) -> dict[str, Any]:
        """Trigger a media input action."""

        data = {"mediaAction": action.name}
        if name:
            data["inputName"] = name
        if uuid:
            data["inputUuid"] = uuid
        return await self.obs_request("TriggerMediaInputAction", data=data)

    def event_handler(
        self, kind: str, handler: Callable[[str, dict[str, Any]], None]
    ) -> None:
        """Register an event handler."""

        # assert kind not in self.event_handlers, kind
        self.event_handlers[kind] = handler

    def handle_event(self, kind: str, data: dict[str, Any]) -> None:
        """Handle an event from OBS."""

        level = logging.INFO

        if kind in self.event_handlers:
            self.event_handlers[kind](kind, data)
            level = logging.DEBUG

        # update state based on some of these events at some point

        self.logger.log(level, "OBS event '%s' (%s).", kind, data)

    def _process_result(self, msg_data: dict[str, Any]) -> None:
        """jank way of updating telemetry"""

        if (
            msg_data["requestType"] in ("GetStats", "GetRecordStatus")
            and msg_data["requestStatus"]["result"]
        ):
            for key, val in msg_data.get("responseData", {}).items():
                snake = to_snake(key)
                if snake in self.channels:
                    self.channels[snake].raw.value = val

    async def process_text(self, data: str) -> bool:
        """Process a text frame."""

        msg = loads(data)
        op = WebSocketOpCode(msg["op"])
        msg_data = msg["d"]

        level = logging.DEBUG

        match op:
            case WebSocketOpCode.HELLO:
                self.obs_send(
                    WebSocketOpCode.IDENTIFY,
                    {"rpcVersion": msg_data["rpcVersion"]},
                )

            case WebSocketOpCode.IDENTIFIED:
                self.identified.set()

            case WebSocketOpCode.REQUESTRESPONSE:
                ident = msg_data["requestId"]
                if ident in self.request_events:
                    self.request_data[ident] = (
                        msg_data["requestStatus"],
                        msg_data.get("responseData", {}),
                    )
                    self._process_result(msg_data)
                    self.request_events[ident].set()

            case WebSocketOpCode.REQUESTBATCHRESPONSE:
                ident = msg_data["requestId"]
                if ident in self.request_events:
                    self.batch_data[ident] = msg_data["results"]
                    for result in self.batch_data[ident]:
                        self._process_result(result)
                    self.request_events[ident].set()

            case WebSocketOpCode.EVENT:
                self.handle_event(
                    msg_data["eventType"], msg_data.get("eventData", {})
                )

            case _:
                level = logging.INFO

        self.logger.log(level, "Received '%s' message: %s.", op.name, msg_data)

        return True


class ObsWebsocket(WebsocketConnectionFactory[ObsWebsocketConnection]):
    """WebSocket null-connection factory."""

    kind = ObsWebsocketConnection
