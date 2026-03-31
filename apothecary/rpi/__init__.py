"""
A module implementing interfaces for Raspberry Pi projects.
"""

# built-in
import asyncio
from typing import Optional

# third-party
from runtimepy.net.arbiter.info import AppInfo
from runtimepy.net.arbiter.tcp.json import TcpJsonMessageConnection

# internal
from apothecary import PKG_NAME


async def remote_cmd(
    conn: TcpJsonMessageConnection, *args: str, strict: bool = True
) -> tuple[bool, Optional[str], Optional[str]]:
    """Issue a remote command."""

    result = (
        await conn.wait_json(
            {
                "bus": {
                    "key": "exec",
                    "data": {"args": [*args]},
                    "send_ro": False,
                }
            }
        )
    )["bus"][PKG_NAME]

    success = result["returncode"] == 0

    if strict and not success:
        assert False, args

    return (
        success,
        result.get("stdout"),
        result.get("stderr"),
    )


async def record(app: AppInfo) -> int:
    """Record a Raspberry Pi demo."""

    conn = app.single(pattern="record", kind=TcpJsonMessageConnection)

    # connect relay to a power channel, create video control struct, then
    # use channel-value setting to control

    # Turn on relay.
    await remote_cmd(conn, "gpioset", "-t0", "GPIO27=1")

    # next: attempt to connect to DUT (also with TcpJsonMessageConnection?)
    app.logger.info("%s:%d", app.config["dut_hostname"], app.ports["tcp_json"])
    await asyncio.sleep(5)

    # Turn off relay.
    await remote_cmd(conn, "gpioset", "-t0", "GPIO27=0")

    return 0
