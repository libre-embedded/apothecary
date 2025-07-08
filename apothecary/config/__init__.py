"""
A module implementing package configuration interfaces.
"""

# built-in
from typing import Any

# third-party
from vcorelib.io import ARBITER, DEFAULT_INCLUDES_KEY
from vcorelib.paths.find import find_file

# internal
from apothecary import PKG_NAME


def svgen_confg(name: str = "guild", sub: str = "svgen") -> dict[str, Any]:
    """Load svgen configuration data from this package."""

    path = find_file(f"package://{PKG_NAME}/{sub}/{name}.yaml", strict=True)
    assert path is not None
    return ARBITER.decode(
        path, require_success=True, includes_key=DEFAULT_INCLUDES_KEY
    ).data
