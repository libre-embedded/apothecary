"""
A module implementing interfaces for Raspberry Pi projects.
"""

# built-in
import asyncio
from typing import Optional, cast

# third-party
from runtimepy.channel import BoolChannel
from runtimepy.net.arbiter.info import AppInfo, RuntimeStruct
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


async def command_queue_handler(
    stop: asyncio.Event,
    conn: TcpJsonMessageConnection,
    queue: asyncio.Queue[list[str]],
) -> None:
    """Process remote commands."""

    while not stop.is_set():
        cmds = []
        while not queue.empty():
            cmds.append(queue.get_nowait())

        if cmds:
            await asyncio.gather(*(remote_cmd(conn, *x) for x in cmds))

        # need to await queue and stop at same time
        await asyncio.sleep(0.1)


async def record(app: AppInfo) -> int:
    """Record a Raspberry Pi demo."""

    name = "record"
    conn = app.single(pattern=name, kind=TcpJsonMessageConnection)
    struct = list(app.search_structs(RuntimeStruct, pattern=name))[0]

    queue: asyncio.Queue[list[str]] = asyncio.Queue()

    name = "power_gpio"
    power_gpio: int = app.config[name]  # type: ignore

    def power_handler(_: bool, new: bool) -> None:
        """Publish to a queue."""

        queue.put_nowait(
            ["gpioset", "-t0", f"GPIO{power_gpio}={'1' if new else '0'}"]
        )

    cast(BoolChannel, struct.env[name][0]).raw.register_callback(power_handler)

    # Start commanding interface.
    task = asyncio.create_task(command_queue_handler(app.stop, conn, queue))

    # Turn on relay.
    struct.env[name] = True

    # next: attempt to connect to DUT (also with TcpJsonMessageConnection?)
    app.logger.info("%s:%d", app.config["dut_hostname"], app.ports["tcp_json"])
    await asyncio.sleep(5)

    # Turn off relay.
    struct.env[name] = False

    # better way to do this?
    while not queue.empty():
        await asyncio.sleep(0.1)

    app.stop.set()
    await task

    return 0
