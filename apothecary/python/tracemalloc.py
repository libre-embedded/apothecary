"""
A module implementing interfaces for tracemalloc.

https://docs.python.org/3/library/tracemalloc.html
"""

# built-in
from contextlib import contextmanager
import tracemalloc
from typing import Iterator, Optional

# third-party
from runtimepy.net.arbiter.info import RuntimeStruct


@contextmanager
def tracemalloc_running(nframe: int = 1) -> Iterator[tracemalloc.Snapshot]:
    """Manage tracemalloc running as a context."""

    tracemalloc.start(nframe)
    try:
        yield tracemalloc.take_snapshot()
    finally:
        tracemalloc.stop()


class TracemallocStruct(RuntimeStruct):
    """A struct implementing a runtime interface to tracemalloc."""

    prev_snapshot: Optional[tracemalloc.Snapshot]

    def init_env(self) -> None:
        """Initialize this sample environment."""

        # Statistic channels.
        self.env.int_channel(
            "tracemalloc_memory",
            description="tracemalloc.get_tracemalloc_memory()",
        )
        self.env.int_channel(
            "traceback_limit", description="tracemalloc.get_traceback_limit()"
        )
        self.env.int_channel(
            "current", description="tracemalloc.get_traced_memory()"
        )
        self.env.int_channel(
            "peak", description="tracemalloc.get_traced_memory()"
        )

        # Initialize.
        self.prev_snapshot = None

    def handle_diff(self, diff: tracemalloc.StatisticDiff) -> None:
        """Log diffs."""

        source = diff.traceback[0].filename
        if "site-packages" in source:
            source = source.split("site-packages")[1][1:]

        self.logger.info(
            "count=%d, count_diff=%d, size=%d, size_diff=%d (%s:%d)",
            diff.count,
            diff.count_diff,
            diff.size,
            diff.size_diff,
            # Assume one-depth traceback.
            source,
            diff.traceback[0].lineno,
        )

    def poll(self) -> None:
        """
        A method that other runtime entities can call to perform canonical
        updates to this struct's environment.
        """

        if tracemalloc.is_tracing():
            curr = tracemalloc.take_snapshot()

            # Don't trace while analyzing.
            tracemalloc.stop()

            # Write to environment.
            self.env.set(
                "tracemalloc_memory", tracemalloc.get_tracemalloc_memory()
            )
            current, peak = tracemalloc.get_traced_memory()
            self.env.set("current", current)
            self.env.set("peak", peak)
            self.env.set("traceback_limit", tracemalloc.get_traceback_limit())

            if self.prev_snapshot is not None:
                for diff in curr.compare_to(
                    self.prev_snapshot, "lineno", cumulative=True
                ):
                    self.handle_diff(diff)

            self.prev_snapshot = curr

        # Start tracing.
        if not tracemalloc.is_tracing():
            tracemalloc.start()
