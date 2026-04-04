"""
A module implementing interfaces for Raspberry Pi projects.
"""

# built-in
import asyncio
from contextlib import suppress
from typing import Optional, cast

# third-party
from runtimepy.channel import BoolChannel
from runtimepy.net.arbiter.info import AppInfo, RuntimeStruct
from runtimepy.net.arbiter.tcp.json import TcpJsonMessageConnection

# internal
from apothecary import PKG_NAME

RemoteCommandResult = tuple[bool, Optional[str], Optional[str]]


async def remote_cmd(
    conn: TcpJsonMessageConnection, *args: str, strict: bool = True
) -> RemoteCommandResult:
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

    queue_task: Optional[asyncio.Task[list[str]]] = None

    stop_task = asyncio.create_task(stop.wait())

    cmd_tasks: list[asyncio.Task[RemoteCommandResult]] = []

    while not stop_task.done():
        if queue_task is None:
            queue_task = asyncio.create_task(queue.get())

        done, _ = await asyncio.wait(
            [queue_task, stop_task] + cmd_tasks,  # type: ignore
            return_when=asyncio.FIRST_COMPLETED,
        )

        for task in done:
            if task in cmd_tasks:
                cmd_tasks.remove(task)  # type: ignore
                queue.task_done()
                # could log result

        # Start remote command.
        if queue_task in done:
            with suppress(asyncio.queues.QueueShutDown):
                cmd_tasks.append(
                    asyncio.create_task(remote_cmd(conn, *queue_task.result()))
                )
            queue_task = None


async def record(app: AppInfo) -> int:
    """Record a Raspberry Pi demo."""

    name = "record"
    struct = list(app.search_structs(RuntimeStruct, pattern=name))[0]
    queue: asyncio.Queue[list[str]] = asyncio.Queue()

    # Start commanding interface.
    conn = app.single(pattern=name, kind=TcpJsonMessageConnection)
    task = asyncio.create_task(command_queue_handler(app.stop, conn, queue))

    # Set up power control interface.
    name = "power_gpio"
    power_gpio: int = app.config[name]  # type: ignore

    def power_handler(_: bool, new: bool) -> None:
        """Publish to a queue."""

        queue.put_nowait(
            ["gpioset", "-t0", f"GPIO{power_gpio}={'1' if new else '0'}"]
        )

    cast(BoolChannel, struct.env[name][0]).raw.register_callback(power_handler)

    # set up obs

    # (begin application)

    # Turn on relay.
    struct.env[name] = True
    await queue.join()

    # Wait for device to boot.
    dut_hostname = str(app.config["dut_hostname"])
    # while (
    #     not app.stop.is_set()
    # and not (await remote_cmd(conn, "ping", dut_hostname, strict=False))[0]
    # ):
    #     await asyncio.sleep(0.5)

    # switch obs scene (open loop delay?)

    # wait for ping to respond

    # next: attempt to connect to DUT (also with TcpJsonMessageConnection?)
    app.logger.info("%s:%d", dut_hostname, app.ports["tcp_json"])
    await asyncio.sleep(1)

    # Turn off relay and shut down application.
    struct.env[name] = False
    await queue.join()
    queue.shutdown()
    app.stop.set()
    await task

    return 0
