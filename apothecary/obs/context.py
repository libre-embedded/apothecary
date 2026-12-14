"""
A module implementing an OBS film interface as a managed context for
runtimepy applications.
"""

# built-in
import asyncio
from collections.abc import AsyncIterator, Iterator
from contextlib import AsyncExitStack, asynccontextmanager, contextmanager
from pathlib import Path

# third-party
from runtimepy.net.arbiter.info import AppInfo

# internal
from apothecary.obs import ObsActions, ObsWebsocketConnection, build_request
from apothecary.obs.film import ObsFilm
from apothecary.obs.settings import VideoType


def app_common_path(app: AppInfo, *parts: str) -> Path:
    """Get path to shared video assets."""

    path = Path(app.config_param("asset_unix", "", strict=True), "common")
    path.mkdir(parents=True, exist_ok=True)
    return path.joinpath(*parts)


def common_overlay_path(app: AppInfo) -> Path:
    """Get the path to the shared overlay video."""
    suffix = app.config_param("animation_suffix", "webm")
    return app_common_path(app, f"overlay.{suffix}")


def obs_asset_path(app: AppInfo, *parts: str) -> Path:
    """Should be a local-disk path (not a network share)."""

    return Path(app.config_param("asset_unix", "", strict=True)).joinpath(
        *parts
    )


def app_videos_path(app: AppInfo) -> Path:
    """Get path to videos."""

    return obs_asset_path(app, app.config_param("videos_subdir", ""))


def app_windows_common(app: AppInfo, *parts: str) -> str:
    """Get common asset path for Windows."""

    asset_prefix = app.config_param("asset_prefix", "", strict=True)
    sep = "\\" if "\\" in asset_prefix else "/"

    result = asset_prefix + f"common{sep}"
    for part in parts:
        result += f"{part}{sep}"
    return result


def app_windows_prefix(app: AppInfo, *parts: str) -> str:
    """Get a Windows path string for OBS."""

    asset_prefix = app.config_param("asset_prefix", "", strict=True)
    subdir = app.config_param("asset_subdir", "")

    sep = "\\" if "\\" in asset_prefix else "/"

    if subdir:
        asset_prefix += f"{subdir}{sep}"

    for part in parts:
        asset_prefix += f"{part}{sep}"

    return asset_prefix


@asynccontextmanager
async def obs_film(
    app: AppInfo,
    init: bool = True,
    kind: VideoType = None,
    recordings_name: str = "recordings",
    record_audio: bool = False,
    aux_input: str = "Mic/Aux",
) -> AsyncIterator[tuple[ObsFilm, str]]:
    """Create an OBS film instance as a managed context."""

    conn = app.single(kind=ObsWebsocketConnection)

    # Create recordings directory.
    app_videos_path(app).joinpath(recordings_name).mkdir(
        parents=True, exist_ok=True
    )

    async with AsyncExitStack() as stack:
        await asyncio.sleep(1.5)  # prevent OBS crash
        film = ObsFilm(stack, conn)
        if init:
            await film.init()

        if kind is not None:
            assert init
            await kind.apply(app, film)

        # Set recording directory.
        record_dir = (await film.conn.obs_request("GetRecordDirectory"))[
            "recordDirectory"
        ]
        asset_prefix = app_windows_prefix(app)
        expected = asset_prefix + recordings_name
        if record_dir != expected:
            await film.conn.obs_request(
                "SetRecordDirectory", data={"recordDirectory": expected}
            )
            app.logger.info("Set recording directory to '%s'.", expected)

        # Set aux input mute state.
        await conn.obs_request(
            "SetInputMute",
            data={"inputName": aux_input, "inputMuted": not record_audio},
        )
        await film.set_input_tracks(
            aux_input, [1, 2, 3] if record_audio else []
        )

        # not implemented: manage recording output channel count

        yield film, asset_prefix

        await asyncio.sleep(0.5)  # prevent OBS crash


@contextmanager
def recording_scope(
    actions: ObsActions, do_record: bool = True
) -> Iterator[None]:
    """
    Add a recording scope to the beginning and end of an OBS actions list.
    """

    if do_record:
        actions.append(build_request("StartRecord")[1])

    yield

    if do_record:
        actions.append(build_request("StopRecord")[1])

    actions.extend(
        [
            build_request("GetStats")[1],
            build_request("GetRecordStatus")[1],
        ]
    )
