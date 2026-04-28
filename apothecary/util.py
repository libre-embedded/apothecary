"""
A module implementing uncategorized utilities.
"""

# built-in
from asyncio.subprocess import PIPE
from logging import INFO, getLogger
from pathlib import Path

# third-party
from runtimepy.net.arbiter.config import ConfigObject
from runtimepy.net.server import RuntimepyServerConnection
from runtimepy.util import read_binary
from vcorelib import DEFAULT_ENCODING
from vcorelib.asyncio.cli import run_command, run_shell
from vcorelib.dict import GenericStrDict
from vcorelib.io.bus import BUS
from vcorelib.logging import LoggerType

# internal
from apothecary import PKG_NAME
from apothecary.libre_embedded.constants import LIBRE, LIBRE_STR, ROOT

SYS = ROOT.joinpath("sys")
PROC = ROOT.joinpath("proc")
LOG = getLogger(__name__)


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


async def exec_payload(
    payload: GenericStrDict, outbox: GenericStrDict, logger: LoggerType = None
) -> None:
    """Handle command execution from dictionary data."""

    stdin = payload.get("stdin")
    if stdin:
        stdin = stdin.encode()

    if logger is None:
        logger = LOG

    if payload.get("shell", False):
        result = await run_shell(
            logger,
            *payload.get("args", []),
            stdin=stdin,
            stdout=PIPE,
            stderr=PIPE,
            level=payload.get("level", INFO),
        )
    else:
        result = await run_command(
            logger,
            *payload.get("args", []),
            stdin=stdin,
            stdout=PIPE,
            stderr=PIPE,
            level=payload.get("level", INFO),
        )

    outbox["returncode"] = result.proc.returncode
    if result.stdout:
        outbox["stdout"] = result.stdout.decode()
        logger.info(outbox["stdout"])
    if result.stderr:
        outbox["stderr"] = result.stderr.decode()
        logger.warning(outbox["stderr"])


def add_lan_bus_messages(_: ConfigObject) -> None:
    """Add capabilities to LAN deployments."""

    BUS.register("exec", PKG_NAME, exec_payload)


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
