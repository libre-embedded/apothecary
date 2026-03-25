"""
A module implementing uncategorized utilities.
"""

# built-in
from pathlib import Path

# third-party
from runtimepy.net.arbiter.config import ConfigObject
from runtimepy.net.server import RuntimepyServerConnection
from runtimepy.util import read_binary
from vcorelib import DEFAULT_ENCODING

# internal
from apothecary.libre_embedded.constants import LIBRE, LIBRE_STR, ROOT

SYS = ROOT.joinpath("sys")
PROC = ROOT.joinpath("proc")


def libre_repo_path(
    repo: str, owner: str = LIBRE_STR, strict: bool = True
) -> Path:
    """Locate a source repository path."""

    result = LIBRE.joinpath("src", owner, repo)
    if strict:
        assert result.is_dir(), result

    return result


def disable_ui_psutil(data: ConfigObject) -> None:
    """Disable UI struct's system metrics (we're bringing our own)."""

    for struct in data.get("structs", []):
        if struct["name"] == "ui":
            struct_cfg = struct.setdefault("config", {})
            struct_cfg["psutil"] = False


def add_web_server_paths(_: ConfigObject) -> None:
    """Add some disk paths to runtimepy's HTTP server."""

    # Add markdown sources.
    for path in [
        libre_repo_path(".github").joinpath("md"),
        LIBRE.joinpath("static"),
    ]:
        if path not in RuntimepyServerConnection.class_paths:
            RuntimepyServerConnection.class_paths.append(path)


class AsyncPollable:
    """A simple class declaring a 'poll' interface."""

    async def poll(self) -> None:
        """Poll this instance."""


async def aread_str(path: Path) -> str:
    """Read String file contents."""
    return (await read_binary(path)).decode()


def proc_path_exists(*path: str) -> bool:
    """Determine if some /proc/ path exists."""
    return PROC.joinpath(*path).exists()


async def parse_proc_file(*path: str) -> dict[str, str]:
    """Parse a linux proc file."""

    contents = {}
    for line in (await aread_str(PROC.joinpath(*path))).split("\n")[:-1]:
        key, val = line.split(":")
        contents[key] = val.strip()

    return contents


def read_str(path: Path) -> str:
    """Read file contents as a string."""

    with path.open("r", encoding=DEFAULT_ENCODING) as f:
        contents = f.read()
    return contents
