"""
A module implementing project workflow OBS interactions.
"""

# built-in
from typing import Any

# internal
from apothecary.obs.film import AudioMonitorType, ObsFilm

DEFAULT_HEALER = "healer1"
DEFAULT_DPS = "dps1"
BORDER_PX = 8


async def setup_healer_scene(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    asset: str = DEFAULT_HEALER,
    transition_duration: int = None,
    game_volume: float = None,
    game_logo_x_offset: int = 0,
) -> list[str]:
    """Set up the fullscreen healer scene."""

    video_sources = []

    await film.add_scene(
        scene, switch=True, transition_duration=transition_duration
    )
    await film.set_current_transition()

    # move to top (last), create color correction filter for opacity, always
    # start on this scene and animate opacity fade from 1 to 0 (open loop
    # config)
    # await film.create_input(
    #     f"{scene} Background",
    #     "image_source",
    #     scene=scene,
    #     file=f"{asset_prefix}guild-16x9-circle-1920x1080.png",
    #     lock=True,
    # )

    source = f"{scene} Main"
    await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{asset}.avi",
        lock=True,
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[1],
        monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
        volume=game_volume,
    )
    video_sources.append(source)

    source = f"{scene} Audio Logo"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{asset}_circle.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        positionX=1664 - (BORDER_PX + game_logo_x_offset),
        positionY=BORDER_PX,
        lock=True,
    )

    source = f"{scene} Border"
    await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{asset}_purple.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        lock=True,
        tracks=[],
    )
    video_sources.append(source)

    return video_sources


async def setup_dps_scene(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    asset: str = DEFAULT_DPS,
    transition_duration: int = None,
    game_volume: float = None,
    game_logo_x_offset: int = 0,
) -> list[str]:
    """Set up the fullscreen healer scene."""

    video_sources = []

    await film.add_scene(
        scene, switch=True, transition_duration=transition_duration
    )
    await film.set_current_transition()

    # move to top (last), create color correction opacity filter (set to 0),
    # always end film on this scene and fade from 0 to 1 (open loop config)
    # await film.create_input(
    #     f"{scene} Background",
    #     "image_source",
    #     scene=scene,
    #     file=f"{asset_prefix}guild-16x9-circle-yellow-1920x1080.png",
    #     lock=True,
    # )

    source = f"{scene} Main"
    await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{asset}.avi",
        lock=True,
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[1],
        monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
        volume=game_volume,
    )
    video_sources.append(source)

    source = f"{scene} Audio Logo"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{asset}_circle-yellow.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        positionX=1664 - (BORDER_PX + game_logo_x_offset),
        positionY=BORDER_PX,
        lock=True,
    )

    source = f"{scene} Border"
    await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{asset}_yellow.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        lock=True,
        tracks=[],
    )
    video_sources.append(source)

    return video_sources


DEFAULT_LAYOUT_WIDTH = 5120
CROP_KWARGS: dict[int, dict[str, Any]] = {
    DEFAULT_LAYOUT_WIDTH: {  # needs updating
        "cropLeft": 130,
        "cropRight": 1570,
        "cropTop": 876,
        "cropBottom": 152,
    },
    DEFAULT_LAYOUT_WIDTH
    // 2: {  # needs updating
        "cropLeft": 160,
        "cropRight": 1506,
        "cropTop": 870,
        "cropBottom": 147,
    },
    3440: {  # need to check each class with secondary resource, needs y offset
        "cropLeft": 114,
        "cropRight": 1563,
        "cropTop": 791,
        "cropBottom": 174,
    },
}

X_OFFSET = 369
OPACITY = 0.6


async def healer_dps_healthbars(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    healer: str = DEFAULT_HEALER,
    dps: str = DEFAULT_DPS,
    y_offset: int = 0,
    layout_width: int = DEFAULT_LAYOUT_WIDTH,
) -> list[str]:
    """Add health bar overlays for H/D scene."""

    video_sources: list[str] = []

    source = f"{scene} Healer Health Bar (Left)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{healer}.avi",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[],
        mute=True,
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        lock=True,
        positionX=X_OFFSET,
        positionY=BORDER_PX + y_offset,
        **CROP_KWARGS[layout_width],
    )
    await film.create_source_filter(
        "Opacity",
        "color_filter_v2",
        source=source,
        opacity=OPACITY,
    )

    source = f"{scene} DPS Health Bar (Right)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{dps}.avi",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[],
        mute=True,
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        lock=True,
        positionX=X_OFFSET + 960,
        positionY=BORDER_PX + y_offset,
        **CROP_KWARGS[layout_width],
    )
    await film.create_source_filter(
        "Opacity", "color_filter_v2", source=source, opacity=OPACITY
    )

    return video_sources


async def setup_healer_dps(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    healer: str = DEFAULT_HEALER,
    dps: str = DEFAULT_DPS,
    transition_duration: int = None,
    game_volume: float = None,
    healthbar_y_offset: int = 0,
    layout_width: int = DEFAULT_LAYOUT_WIDTH,
) -> list[str]:
    """Set up healer/dps scene."""

    video_sources: list[str] = []

    await film.add_scene(
        scene, switch=True, transition_duration=transition_duration
    )
    await film.set_current_transition()

    # could remove these
    # await film.create_input(
    #     f"{scene} Background Left",
    #     "image_source",
    #     scene=scene,
    #     file=f"{asset_prefix}guild-8x9-960x1080.png",
    #     lock=True,
    # )
    # _, item_id = await film.create_input(
    #     f"{scene} Background Right",
    #     "image_source",
    #     scene=scene,
    #     file=f"{asset_prefix}guild-8x9-yellow-960x1080.png",
    # )
    # await film.set_transform(item_id, scene=scene, positionX=960, lock=True)

    source = f"{scene} Healer (Left)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{healer}.avi",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        balance=0.0,
        tracks=[1],
        monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
        volume=game_volume,
    )
    video_sources.append(source)
    await film.set_transform(
        item_id, scene=scene, lock=True, cropLeft=480, cropRight=480
    )

    source = f"{scene} Healer Audio Logo (Left)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{healer}_circle.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        lock=True,
        positionX=BORDER_PX,
        positionY=BORDER_PX,
    )

    source = f"{scene} DPS (Right)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{dps}.avi",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        balance=1.0,
        tracks=[1],
        monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
        volume=game_volume,
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        lock=True,
        cropLeft=480,
        cropRight=480,
        positionX=960,
    )

    source = f"{scene} DPS Audio Logo (Right)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{dps}_circle-yellow.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        positionX=1664 - BORDER_PX,
        positionY=BORDER_PX,
        lock=True,
    )

    source = f"{scene} Border Left"
    await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{healer}_half.webm",
        lock=True,
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    video_sources.append(source)

    source = f"{scene} Border Right"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{dps}_yellow-half.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    await film.set_transform(item_id, scene=scene, positionX=960, lock=True)
    video_sources.append(source)

    video_sources.extend(
        await healer_dps_healthbars(
            film,
            scene,
            asset_prefix,
            healer=healer,
            dps=dps,
            y_offset=healthbar_y_offset,
            layout_width=layout_width,
        )
    )

    return video_sources


async def dps_healer_healthbars(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    healer: str = DEFAULT_HEALER,
    dps: str = DEFAULT_DPS,
    y_offset: int = 0,
    layout_width: int = DEFAULT_LAYOUT_WIDTH,
) -> list[str]:
    """Add health bar overlays for D/H scene."""

    video_sources: list[str] = []

    source = f"{scene} DPS Health Bar (Left)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{dps}.avi",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[],
        mute=True,
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        lock=True,
        positionX=X_OFFSET,
        positionY=BORDER_PX + y_offset,
        **CROP_KWARGS[layout_width],
    )
    await film.create_source_filter(
        "Opacity", "color_filter_v2", source=source, opacity=OPACITY
    )

    source = f"{scene} Healer Health Bar (Right)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{healer}.avi",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[],
        mute=True,
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        lock=True,
        positionX=X_OFFSET + 960,
        positionY=BORDER_PX + y_offset,
        **CROP_KWARGS[layout_width],
    )
    await film.create_source_filter(
        "Opacity",
        "color_filter_v2",
        source=source,
        opacity=OPACITY,
    )

    return video_sources


async def setup_dps_healer(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    healer: str = DEFAULT_HEALER,
    dps: str = DEFAULT_DPS,
    transition_duration: int = None,
    game_volume: float = None,
    healthbar_y_offset: int = 0,
    layout_width: int = DEFAULT_LAYOUT_WIDTH,
) -> list[str]:
    """Create dps/healer scene."""

    video_sources: list[str] = []

    await film.add_scene(
        scene, switch=True, transition_duration=transition_duration
    )
    await film.set_current_transition()

    # could remove these
    # await film.create_input(
    #     f"{scene} Background Left",
    #     "image_source",
    #     scene=scene,
    #     file=f"{asset_prefix}guild-8x9-yellow-960x1080.png",
    #     lock=True,
    # )
    # _, item_id = await film.create_input(
    #     f"{scene} Background Right",
    #     "image_source",
    #     scene=scene,
    #     file=f"{asset_prefix}guild-8x9-960x1080.png",
    # )
    # await film.set_transform(item_id, scene=scene, positionX=960, lock=True)

    source = f"{scene} DPS (Left)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{dps}.avi",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        balance=0.0,
        tracks=[1],
        monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
        volume=game_volume,
    )
    video_sources.append(source)
    await film.set_transform(
        item_id, scene=scene, lock=True, cropLeft=480, cropRight=480
    )

    source = f"{scene} DPS Audio Logo (Left)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{dps}_circle-yellow.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        lock=True,
        positionX=BORDER_PX,
        positionY=BORDER_PX,
    )

    source = f"{scene} Healer (Right)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{healer}.avi",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        balance=1.0,
        tracks=[1],
        monitor=AudioMonitorType.MONITOR_AND_OUTPUT,
        volume=game_volume,
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        lock=True,
        cropLeft=480,
        cropRight=480,
        positionX=960,
    )

    source = f"{scene} Healer Audio Logo (Right)"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{healer}_circle.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    video_sources.append(source)
    await film.set_transform(
        item_id,
        scene=scene,
        positionX=1664 - BORDER_PX,
        positionY=BORDER_PX,
        lock=True,
    )

    source = f"{scene} Border Left"
    await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{dps}_yellow-half.webm",
        lock=True,
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    video_sources.append(source)

    source = f"{scene} Border Right"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{healer}_half.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
        tracks=[],
    )
    await film.set_transform(item_id, scene=scene, positionX=960, lock=True)
    video_sources.append(source)

    video_sources.extend(
        await dps_healer_healthbars(
            film,
            scene,
            asset_prefix,
            healer=healer,
            dps=dps,
            y_offset=healthbar_y_offset,
            layout_width=layout_width,
        )
    )

    return video_sources
