"""
A module implementing an svgen configuration interface.
"""

# built-in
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
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command
from vcorelib.logging import LoggerType
from vcorelib.paths.context import tempfile

# internal
from apothecary.config import apothecary_config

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

    @asynccontextmanager
    async def ephemeral_compose(
        self, variant: str, composer: SvgComposer, data: dict[str, Any] = None
    ) -> AsyncIterator[Path]:
        """Get a path to an ephermal cosmic logo."""

        with tempfile(suffix=".svg") as path:
            async with aiofiles.open(
                path, mode="w", encoding=DEFAULT_ENCODING
            ) as output_fd:
                await output_fd.write(
                    self.compose(variant, composer, data=data).encode_str(
                        newlines=False
                    )
                )
            yield path

    @asynccontextmanager
    async def ephemeral_image(
        self,
        logger: LoggerType,
        composer: SvgComposer,
        variant: str = "16x9",
        width: int = 1920,
        height: int = 1080,
        entry: str = "inkscape",
        data: dict[str, Any] = None,
    ) -> AsyncIterator[Path]:
        """Get a path to an ephemeral PNG."""

        async with self.ephemeral_compose(
            variant, composer, data=data
        ) as path:
            with tempfile(suffix=".png") as output:
                await run_command(
                    logger,
                    entry,
                    "-o",
                    str(output),
                    "-w",
                    str(width),
                    "-h",
                    str(height),
                    str(path),
                )
                yield output
