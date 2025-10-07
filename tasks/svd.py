"""
A module implementing interfaces for development using microcontroller SVD
files.
"""

# built-in
from pathlib import Path
from shutil import rmtree
from string import digits
from typing import Any

# third-party
from ifgen.svd import register_processors
from ifgen.svd.group import peripheral_groups, struct_instance
from ifgen.svd.group.base import PeripheralGroup
from ifgen.svd.group.fields import EnumMap, StructMap, struct_fields
from ifgen.svd.task import SvdProcessingTask
from runtimepy.net.arbiter.info import AppInfo
from vcorelib.io import ARBITER
from vcorelib.paths import find_file, rel


def struct_data(
    group: PeripheralGroup,
    structs: StructMap,
    enums: EnumMap,
    min_enum_members: int,
) -> dict[str, Any]:
    """Get struct data for a peripheral group."""

    data: dict[str, Any] = {}
    peripheral = group.root
    peripheral.handle_description(data)

    data["instances"] = [struct_instance(x) for x in group.peripherals]
    size, data["fields"] = struct_fields(
        peripheral.registers,
        structs,
        enums,
        peripheral.base_name(lower=False).rstrip(digits),
        min_enum_members,
    )

    # Too difficult due to padding.
    # data["expected_size"] = size
    del size

    return data


def handle_group(
    output_dir: Path,
    group: PeripheralGroup,
    includes: set[Path],
    min_enum_members: int,
) -> None:
    """Handle a peripheral group."""

    output = output_dir.joinpath("include.yaml")
    includes.add(output)

    structs: StructMap = {}
    enums: EnumMap = {}
    structs[output_dir.name] = struct_data(  # name is only change
        group, structs, enums, min_enum_members
    )

    # Fix up enum data.
    for data in enums.values():
        to_add = {}
        for key, value in data["enum"].items():
            if key.lower() == "null":
                to_add[key + "_"] = value
            else:
                to_add[key] = value

        data["enum"] = dict(
            sorted(to_add.items(), key=lambda item: item[1]["value"])
        )

    ARBITER.encode(output, {"structs": structs, "enums": enums})


async def dev(app: AppInfo) -> int:
    """A developmental application."""

    path = find_file(
        "package://ifgen/svd/rp2040.svd", logger=app.logger, strict=True
    )
    assert path is not None

    register_processors()
    task = SvdProcessingTask.svd(path, 1)

    # Generate outputs.
    # output = Path("build", "ifgen")
    output = Path("..", "hal-rp2040", "ifgen")
    rmtree(output, ignore_errors=True)
    output.mkdir(parents=True)

    # Organize peripherals into groups based on ones derived from others
    # and process them.
    includes: set[Path] = set()
    for group in peripheral_groups(task.model.peripherals).values():
        output_dir = output.joinpath(group.root.base_name().rstrip(digits))
        output_dir.mkdir(exist_ok=True)
        handle_group(output_dir, group, includes, task.min_enum_width)

    ARBITER.encode(
        output.joinpath("ifgen.yaml"),
        {
            "includes": sorted(  # type: ignore
                (str(rel(x.resolve(), base=output)) for x in includes)
            ),
            "namespace": task.model.namespace(),  # type: ignore
            "struct": {
                "stream": False,
                "codec": False,
                "methods": False,
                "unit_test": False,
            },
            "enum": {"use_map": False, "identifier": False},
        },
    )

    # Write metadata that doesn't currently get used for generation.
    ARBITER.encode(output.joinpath("metadata.json"), task.model.metadata())

    return 0
