"""
A module implementing project workflow OBS interactions.
"""

# internal
from apothecary.obs.film import ObsFilm

DEFAULT_HEALER = "healer1"
DEFAULT_DPS = "dps1"


async def setup_healer_scene(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    asset: str = DEFAULT_HEALER,
    transition_duration: int = None,
) -> list[str]:
    """Set up the fullscreen healer scene."""

    video_sources = []

    await film.add_scene(
        scene, switch=True, transition_duration=transition_duration
    )
    await film.set_current_transition()

    await film.create_input(
        f"{scene} Background",
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild-16x9-1920x1080.png",
        lock=True,
    )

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
    )
    video_sources.append(source)

    source = f"{scene} Audio Logo"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{asset}.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
    )
    video_sources.append(source)
    # await film.create_source_filter(
    #     "Opacity", "color_filter_v2", opacity=0.5, source=source
    # )
    await film.set_transform(item_id, scene=scene, positionX=1664, lock=True)

    source = f"{scene} Border"
    await film.create_input(
        source,
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild_borders-1920x1080.png",
        lock=True,
    )
    await film.create_source_filter(
        "Opacity", "color_filter_v2", opacity=0.5, source=source
    )

    return video_sources


async def setup_dps_scene(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    asset: str = DEFAULT_DPS,
    transition_duration: int = None,
) -> list[str]:
    """Set up the fullscreen healer scene."""

    video_sources = []

    await film.add_scene(
        scene, switch=True, transition_duration=transition_duration
    )
    await film.set_current_transition()

    await film.create_input(
        f"{scene} Background",
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild-16x9-yellow-1920x1080.png",
        lock=True,
    )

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
    )
    video_sources.append(source)

    source = f"{scene} Audio Logo"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=f"{asset_prefix}{asset}.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
    )
    video_sources.append(source)
    # await film.create_source_filter(
    #     "Opacity", "color_filter_v2", opacity=0.5, source=source
    # )
    await film.set_transform(item_id, scene=scene, positionX=1664, lock=True)

    source = f"{scene} Border"
    await film.create_input(
        source,
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild_borders-yellow-1920x1080.png",
        lock=True,
    )
    await film.create_source_filter(
        "Opacity", "color_filter_v2", opacity=0.5, source=source
    )

    return video_sources


async def setup_healer_dps(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    healer: str = DEFAULT_HEALER,
    dps: str = DEFAULT_DPS,
    transition_duration: int = None,
) -> list[str]:
    """Set up healer/dps scene."""

    video_sources: list[str] = []

    await film.add_scene(
        scene, switch=True, transition_duration=transition_duration
    )
    await film.set_current_transition()

    await film.create_input(
        f"{scene} Background Left",
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild-8x9-960x1080.png",
        lock=True,
    )

    _, item_id = await film.create_input(
        f"{scene} Background Right",
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild-8x9-yellow-960x1080.png",
    )
    await film.set_transform(item_id, scene=scene, positionX=960, lock=True)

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
        local_file=f"{asset_prefix}{healer}.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        lock=True,
        mute=True,
    )
    video_sources.append(source)
    # await film.create_source_filter(
    #     "Opacity", "color_filter_v2", opacity=0.5, source=source, lock=True
    # )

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
        local_file=f"{asset_prefix}{dps}.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
    )
    video_sources.append(source)
    # await film.create_source_filter(
    #     "Opacity", "color_filter_v2", opacity=0.5, source=source, lock=True
    # )
    await film.set_transform(item_id, scene=scene, positionX=1664, lock=True)

    source = f"{scene} Border Left"
    await film.create_input(
        source,
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild_borders-half-960x1080.png",
        lock=True,
    )
    await film.create_source_filter(
        "Opacity", "color_filter_v2", opacity=0.5, source=source
    )

    source = f"{scene} Border Right"
    _, item_id = await film.create_input(
        source,
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild_borders-yellow-half-960x1080.png",
    )
    await film.create_source_filter(
        "Opacity", "color_filter_v2", opacity=0.5, source=source
    )
    await film.set_transform(item_id, scene=scene, positionX=960, lock=True)

    return video_sources


async def setup_dps_healer(
    film: ObsFilm,
    scene: str,
    asset_prefix: str,
    healer: str = DEFAULT_HEALER,
    dps: str = DEFAULT_DPS,
    transition_duration: int = None,
) -> list[str]:
    """Create dps/healer scene."""

    video_sources: list[str] = []

    await film.add_scene(
        scene, switch=True, transition_duration=transition_duration
    )
    await film.set_current_transition()

    await film.create_input(
        f"{scene} Background Left",
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild-8x9-yellow-960x1080.png",
        lock=True,
    )

    _, item_id = await film.create_input(
        f"{scene} Background Right",
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild-8x9-960x1080.png",
    )
    await film.set_transform(item_id, scene=scene, positionX=960, lock=True)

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
        local_file=f"{asset_prefix}{dps}.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        lock=True,
        mute=True,
    )
    video_sources.append(source)
    # await film.create_source_filter(
    #     "Opacity", "color_filter_v2", opacity=0.5, source=source, lock=True
    # )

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
        local_file=f"{asset_prefix}{healer}.webm",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        mute=True,
    )
    video_sources.append(source)
    # await film.create_source_filter(
    #     "Opacity", "color_filter_v2", opacity=0.5, source=source, lock=True
    # )
    await film.set_transform(item_id, scene=scene, positionX=1664, lock=True)

    source = f"{scene} Border Left"
    await film.create_input(
        source,
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild_borders-yellow-half-960x1080.png",
        lock=True,
    )
    await film.create_source_filter(
        "Opacity", "color_filter_v2", opacity=0.5, source=source
    )

    source = f"{scene} Border Right"
    _, item_id = await film.create_input(
        source,
        "image_source",
        scene=scene,
        file=f"{asset_prefix}guild_borders-half-960x1080.png",
    )
    await film.create_source_filter(
        "Opacity", "color_filter_v2", opacity=0.5, source=source
    )
    await film.set_transform(item_id, scene=scene, positionX=960, lock=True)

    return video_sources
