"""
A module implementing FFT and raw-waveform OBS interfaces.
"""

# built-in
from typing import Any, AsyncIterator

# internal
from apothecary.obs.film import ObsFilm


async def add_fft_sources(
    film: ObsFilm,
    scene: str,
    prefix: str,
    suffix: str,
    canvas_height: int,
    canvas_width: int,
    name_suffix: str = "",
) -> AsyncIterator[str]:
    """Add fft-animation sources to OBS scene."""

    is_portrait = canvas_height > canvas_width

    source = f"left_fft{name_suffix}"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=prefix + f"{source}.{suffix}",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[],
        mute=True,
    )
    transform_kwargs: dict[str, Any] = {
        "scene": scene,
        "rotation": 270,
        "positionY": canvas_height,
        "lock": True,
    }
    if is_portrait:
        await film.set_transform(
            item_id,
            scaleX=canvas_height / canvas_width,
            **transform_kwargs,
        )
    else:
        await film.set_transform(
            item_id,
            scaleY=(canvas_width // 2) / (canvas_height // 2),
            **transform_kwargs,
        )
    yield source

    source = f"right_fft{name_suffix}"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=prefix + f"{source}.{suffix}",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[],
        mute=True,
    )
    transform_kwargs["rotation"] = 90
    transform_kwargs["positionX"] = canvas_width
    if is_portrait:
        await film.set_transform(
            item_id,
            scaleX=-(canvas_height / canvas_width),
            **transform_kwargs,
        )
    else:
        await film.set_transform(
            item_id,
            scaleX=-1,
            scaleY=(canvas_width // 2) / (canvas_height // 2),
            **transform_kwargs,
        )
    yield source


async def add_waveform_sources(
    film: ObsFilm,
    scene: str,
    prefix: str,
    suffix: str,
    canvas_height: int,
    canvas_width: int,
    ext_x_offset: int = None,
    name_suffix: str = "",
) -> AsyncIterator[str]:
    """Add waveform-animation sources to OBS scene."""

    is_portrait = canvas_height > canvas_width

    waveform_height = 474  # svgen config source of truth
    waveform_width = 800
    source = f"left{name_suffix}"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=prefix + f"{source}.{suffix}",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[],
        mute=True,
    )
    x_offset = waveform_height
    if ext_x_offset is None:
        if not is_portrait:
            ext_x_offset = round(min(canvas_width, canvas_height) * 0.1)
        else:
            ext_x_offset = (canvas_width - (2 * waveform_height)) // 4
    x_offset += ext_x_offset

    await film.set_transform(
        item_id,
        scene=scene,
        rotation=90,
        width=canvas_height,
        scaleX=canvas_height / waveform_width,
        positionX=x_offset,
        lock=True,
    )
    yield source
    source = f"right{name_suffix}"
    _, item_id = await film.create_input(
        source,
        "ffmpeg_source",
        scene=scene,
        local_file=prefix + f"{source}.{suffix}",
        restart_on_activate=False,
        pause=True,
        hw_decode=True,
        tracks=[],
        mute=True,
    )
    await film.set_transform(
        item_id,
        scene=scene,
        width=canvas_height,
        rotation=90,
        scaleX=canvas_height / waveform_width,
        scaleY=-1.0,
        positionX=canvas_width - x_offset,
        lock=True,
    )
    yield source
