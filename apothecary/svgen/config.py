"""
A module implementing an svgen configuration interface.
"""

# built-in
from collections import UserDict
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

# third-party
from svgen.attribute.viewbox import ViewBox
from svgen.color.theme.manager import DEFAULT_THEME, THEMES
from svgen.element.svg import Svg, add_background_grid
from vcorelib import DEFAULT_ENCODING
from vcorelib.paths.context import tempfile

# internal
from apothecary.config import apothecary_config
from apothecary.svgen.symbols.cosmic import cosmic_logo_config


class SvgenConfig(UserDict[str, dict[str, Any]]):
    """A class implementing an interface for svgen configs."""

    def __init__(self, name: str = "guild", sub: str = "svgen") -> None:
        """Initialize this instance."""

        original = apothecary_config(name, sub)

        # Set defaults.
        original.setdefault("theme", DEFAULT_THEME)
        original.setdefault("variants", [])
        original.setdefault("height", 100)
        original.setdefault("width", 100)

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

    def svg(self, variant: str) -> Svg:
        """Create an SVG document from a variant's data."""

        cfg = self[variant]
        THEMES.theme = cfg["theme"]
        doc = Svg(ViewBox.from_dict(cfg))
        add_background_grid(
            doc, cfg.get("background", {}), cfg.get("grid", {})
        )
        return doc

    def cosmic_logo(self, variant: str) -> Svg:
        """Create SVG for the cosmic logo."""
        doc = self.svg(variant)
        doc.children.extend(cosmic_logo_config(doc.viewbox.box, self[variant]))
        return doc

    @contextmanager
    def ephemeral_cosmic_logo(self, variant: str) -> Iterator[Path]:
        """Get a path to an ephermal cosmic logo."""
        with tempfile(suffix=".svg") as path:
            with path.open("w", encoding=DEFAULT_ENCODING) as output_fd:
                self.cosmic_logo(variant).encode(output_fd)
            yield path
