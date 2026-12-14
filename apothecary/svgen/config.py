"""
A module implementing an svgen configuration interface.
"""

# built-in
import asyncio
from asyncio.subprocess import PIPE
from collections import UserDict
from collections.abc import AsyncIterator, Callable, Iterable
from contextlib import asynccontextmanager
from copy import deepcopy
from logging import DEBUG, getLogger
from pathlib import Path
from typing import Any

# third-party
import aiofiles
from svgen.attribute.viewbox import ViewBox
from svgen.color.theme.manager import DEFAULT_THEME, THEMES
from svgen.element import Element
from svgen.element.svg import Svg
from vcorelib.asyncio.cli import run_command
from vcorelib.dict import merge_dicts
from vcorelib.paths.context import tempfile

# internal
from apothecary.config import apothecary_config
from apothecary.video import DEFAULT_PX_HEIGHT, DEFAULT_PX_WIDTH

SvgComposer = Callable[[ViewBox, dict[str, Any]], Iterable[Element]]


def null_composer(_: ViewBox, __: dict[str, Any]) -> Iterable[Element]:
    """An element composer that does nothing."""
    return []


SvgComposer2 = Callable[[Svg, dict[str, Any]], Iterable[Element]]
LOG = getLogger(__name__)


class SvgenConfig(UserDict[str, dict[str, Any]]):
    """A class implementing an interface for svgen configs."""

    def __init__(
        self,
        project: str = "guild",
        sub: str = "svgen",
        default_theme: str = DEFAULT_THEME,
        default_height: int = 100,
        default_width: int = 100,
    ) -> None:
        """Initialize this instance."""

        original = apothecary_config(project, sub)

        # Set defaults.
        original.setdefault("theme", default_theme)
        original.setdefault("variants", [])
        original.setdefault("height", default_height)
        original.setdefault("width", default_width)

        variants: dict[str, dict[str, Any]] = {}

        copied = original.copy()
        del copied["variants"]

        for variant in original["variants"]:
            data = copied.copy()
            data.update(variant.get("data", {}))
            variants[variant["name"]] = data

        assert "__root__" not in variants
        variants["__root__"] = copied

        super().__init__(variants)

    def svg(
        self, variant: str, data: dict[str, Any] | None = None
    ) -> tuple[Svg, dict[str, Any]]:
        """Create an SVG document from a variant's data."""

        if data is None:
            data = {}
        cfg = merge_dicts(
            [deepcopy(self[variant]), data], expect_overwrite=True
        )
        cfg.setdefault("background", {})
        cfg.setdefault("grid", {})
        THEMES.theme = cfg["theme"]
        return Svg.app(cfg), cfg

    def compose(
        self,
        variant: str,
        composer: SvgComposer,
        data: dict[str, Any] | None = None,
    ) -> Svg:
        """Create SVG for the cosmic logo."""

        doc, cfg = self.svg(variant, data=data)
        doc.children.extend(composer(doc.viewbox, cfg))
        return doc

    async def bmp(
        self,
        composer: SvgComposer,
        variant: str,
        width: int = DEFAULT_PX_WIDTH,
        height: int = DEFAULT_PX_HEIGHT,
        data: dict[str, Any] | None = None,
    ) -> bytes | None:
        """Get JPEG data for a graphic."""

        result = None

        png_data = await self.png(composer, variant, width, height, data=data)
        if png_data:
            proc = await asyncio.shield(
                run_command(
                    LOG,
                    "convert",
                    "-",
                    "-colorspace",
                    "Gray",
                    "-format",
                    "BMP",
                    "-",
                    stdout=PIPE,
                    stdin=png_data,
                    level=DEBUG,
                )
            )
            if proc.proc.returncode == 0 and proc.stdout:
                result = proc.stdout

        return result

    async def jpeg(
        self,
        composer: SvgComposer,
        variant: str,
        width: int = DEFAULT_PX_WIDTH,
        height: int = DEFAULT_PX_HEIGHT,
        data: dict[str, Any] | None = None,
    ) -> bytes | None:
        """Get JPEG data for a graphic."""

        result = None

        png_data = await self.png(composer, variant, width, height, data=data)
        if png_data:
            proc = await asyncio.shield(
                run_command(
                    LOG,
                    "convert",
                    "-",
                    "-",
                    stdout=PIPE,
                    stdin=png_data,
                    level=DEBUG,
                )
            )
            if proc.proc.returncode == 0 and proc.stdout:
                result = proc.stdout

        return result

    async def png(
        self,
        composer: SvgComposer,
        variant: str,
        width: int = DEFAULT_PX_WIDTH,
        height: int = DEFAULT_PX_HEIGHT,
        entry: str = "inkscape",
        data: dict[str, Any] | None = None,
        suffix: str = "png",
    ) -> bytes | None:
        """Get PNG data for a graphic."""

        result = None

        args = [entry]
        kwargs: dict[str, Any] = {"level": DEBUG}

        # can't render feDropShadow filter
        if entry == "inkscape":
            kwargs["env"] = {"SELF_CALL": "1"}
            args.extend(
                [
                    "-w",
                    str(width),
                    "-h",
                    str(height),
                    "--pipe",
                    f"--export-type={suffix}",
                    "-o",
                    "-",
                ]
            )

        # can't render feDropShadow filter
        elif entry == "convert":
            args.extend(
                [
                    "-background",
                    "none",
                    "-density",
                    f"{width}x{height}",
                    "svg:-",
                    f"{suffix}:-",
                ]
            )

        proc = await asyncio.shield(
            run_command(
                LOG,
                *args,
                stdout=PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                stdin=self.compose(variant, composer=composer, data=data)
                .encode_str(newlines=False)
                .encode(),
                **kwargs,
            )
        )
        if proc.proc.returncode == 0 and proc.stdout:
            result = proc.stdout

        return result

    @asynccontextmanager
    async def ephemeral_png(
        self,
        composer: SvgComposer,
        width: int = DEFAULT_PX_WIDTH,
        height: int = DEFAULT_PX_HEIGHT,
        variant: str = "16x9",
        data: dict[str, Any] | None = None,
        suffix: str = "png",
    ) -> AsyncIterator[Path]:
        """Get a path to an ephemeral PNG."""

        with tempfile(suffix=f".{suffix}") as output:
            async with aiofiles.open(output, mode="wb") as output_fd:
                png_data = await self.png(
                    composer,
                    variant,
                    width=width,
                    height=height,
                    data=data,
                    suffix=suffix,
                )
                if png_data:
                    await output_fd.write(png_data)

            yield output
