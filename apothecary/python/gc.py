"""
A module implementing garbage-collection related interfaces.

https://docs.python.org/3/library/gc.html
"""

# built-in
from argparse import Namespace
import gc
from typing import Optional

# third-party
from runtimepy.channel.environment.command import FieldOrChannel
from runtimepy.net.arbiter.info import RuntimeStruct


class GcStruct(RuntimeStruct):
    """A struct implementing garbage-collection interfaces."""

    num_generations = 3

    def init_env(self) -> None:
        """Initialize this sample environment."""

        desc = "The result of gc.isenabled()."
        self.env.bool_channel("enabled", description=desc)

        desc = "Part of gc.get_count()."
        for idx in range(self.num_generations):
            self.env.int_channel(f"count{idx}", description=desc)

        desc = "Part of gc.get_threshold()."
        for idx in range(self.num_generations):
            self.env.int_channel(f"threshold{idx}", description=desc)

        desc = "Part of gc.get_stats()."
        for idx in range(self.num_generations):
            self.env.int_channel(f"collections{idx}", description=desc)
            self.env.int_channel(f"collected{idx}", description=desc)
            self.env.int_channel(f"uncollectable{idx}", description=desc)

        self.env.int_channel(
            "generation",
            kind="uint8",
            default=2,
            description="Argument for gc.collect() (0-2).",
            commandable=True,
        )

        async def set_debug(
            _: Namespace, __: Optional[FieldOrChannel]
        ) -> None:
            """Invoke gc.set_debug()."""

            gc.set_debug(gc.DEBUG_LEAK)
            self.poll()

        async def collect(_: Namespace, __: Optional[FieldOrChannel]) -> None:
            """Invoke gc.collect()."""

            # Write this to the environment?
            print(gc.collect(self.env.value("generation")))  # type: ignore
            self.poll()

        self.command.register_custom_commands(set_debug, collect)

        self.poll()

    def poll(self) -> None:
        """
        A method that other runtime entities can call to perform canonical
        updates to this struct's environment.
        """

        self.env.set("enabled", gc.isenabled())

        raw = gc.get_count()
        self.env.set("count0", raw[0])
        self.env.set("count1", raw[1])
        self.env.set("count2", raw[2])

        raw = gc.get_threshold()
        self.env.set("threshold0", raw[0])
        self.env.set("threshold1", raw[1])
        self.env.set("threshold2", raw[2])

        stats = gc.get_stats()
        for idx in range(self.num_generations):
            self.env.set(f"collections{idx}", stats[idx]["collections"])
            self.env.set(f"collected{idx}", stats[idx]["collected"])
            self.env.set(f"uncollectable{idx}", stats[idx]["uncollectable"])
