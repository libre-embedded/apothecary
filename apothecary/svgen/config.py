"""
A module implementing an svgen configuration interface.
"""

# built-in
from asyncio.subprocess import PIPE
from collections import UserDict
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Iterable

# third-party
import aiofiles
from svgen.attribute.viewbox import ViewBox
from svgen.color.theme.manager import DEFAULT_THEME, THEMES
from svgen.element import Element
from svgen.element.svg import Svg, add_background_grid
from vcorelib.asyncio.cli import run_command
from vcorelib.logging import LoggerType
from vcorelib.paths.context import tempfile

# internal
from apothecary.config import apothecary_config
from apothecary.video import DEFAULT_PX_HEIGHT, DEFAULT_PX_WIDTH

SvgComposer = Callable[[ViewBox, dict[str, Any]], Iterable[Element]]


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
            data.update(variant["data"])
            variants[variant["name"]] = data

        assert "__root__" not in variants
        variants["__root__"] = copied

        super().__init__(variants)

    def svg(
        self, variant: str, data: dict[str, Any] = None
    ) -> tuple[Svg, dict[str, Any]]:
        """Create an SVG document from a variant's data."""

        cfg = self[variant].copy()
        if data:
            cfg.update(data)

        THEMES.theme = cfg["theme"]
        doc = Svg(ViewBox.from_dict(cfg))
        add_background_grid(
            doc, cfg.get("background", {}), cfg.get("grid", {})
        )
        return doc, cfg

    def compose(
        self, variant: str, composer: SvgComposer, data: dict[str, Any] = None
    ) -> Svg:
        """Create SVG for the cosmic logo."""

        doc, cfg = self.svg(variant, data=data)
        doc.children.extend(composer(doc.viewbox, cfg))
        return doc

    async def jpeg(
        self,
        logger: LoggerType,
        composer: SvgComposer,
        variant: str,
        width: int = DEFAULT_PX_WIDTH,
        height: int = DEFAULT_PX_HEIGHT,
        data: dict[str, Any] = None,
    ) -> bytes:
        """Get JPEG data for a graphic."""

        result = await run_command(
            logger,
            "convert",
            "-",
            "-",
            stdout=PIPE,
            stdin=(
                await self.png(
                    logger, composer, variant, width, height, data=data
                )
            ),
        )
        assert result.proc.returncode == 0
        assert result.stdout
        return result.stdout

    async def png(
        self,
        logger: LoggerType,
        composer: SvgComposer,
        variant: str,
        width: int = DEFAULT_PX_WIDTH,
        height: int = DEFAULT_PX_HEIGHT,
        entry: str = "inkscape",
        data: dict[str, Any] = None,
    ) -> bytes:
        """Get PNG data for a graphic."""

        result = await run_command(
            logger,
            entry,
            "-w",
            str(width),
            "-h",
            str(height),
            "--pipe",
            "--export-type=png",
            "-o",
            "-",
            stdout=PIPE,
            stdin=self.compose(variant, composer, data=data)
            .encode_str(newlines=False)
            .encode(),
        )
        assert result.proc.returncode == 0
        assert result.stdout
        return result.stdout

    @asynccontextmanager
    async def ephemeral_png(
        self,
        logger: LoggerType,
        composer: SvgComposer,
        width: int = DEFAULT_PX_WIDTH,
        height: int = DEFAULT_PX_HEIGHT,
        variant: str = "16x9",
        data: dict[str, Any] = None,
    ) -> AsyncIterator[Path]:
        """Get a path to an ephemeral PNG."""

        with tempfile(suffix=".png") as output:
            async with aiofiles.open(output, mode="wb") as output_fd:
                await output_fd.write(
                    await self.png(
                        logger,
                        composer,
                        variant,
                        width=width,
                        height=height,
                        data=data,
                    )
                )
            yield output
