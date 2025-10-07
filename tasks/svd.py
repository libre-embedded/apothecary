"""
A module implementing interfaces for development using microcontroller SVD
files.
"""

# built-in
from pathlib import Path
import re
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


ENUM_FIXES = {
    "busctrl": {"BUSCTRL_PERFSEL": r"BUSCTRL_PERFSEL\d_PERFSEL\d"},
    "clocks": {
        # Close but not quite.
        # "CLOCKS_CLK_GPOUT_CTRL_AUXSRC": r"CLOCKS_CLK_GPOUT\d_CTRL_AUXSRC"
    },
    "dma": {
        "DMA_CH_CTRL_TRIG_TREQ_SEL": r"DMA_CH\d+_CTRL_TRIG_TREQ_SEL",
        "DMA_CH_CTRL_TRIG_DATA_SIZE": r"DMA_CH\d+_CTRL_TRIG_DATA_SIZE",
        "DMA_CH_CTRL_TRIG_RING_SIZE": r"DMA_CH\d+_CTRL_TRIG_RING_SIZE",
    },
}


def update_enums(structs: StructMap, curr: str, new: str) -> None:
    """Update struct data from an enum name change."""

    for data in structs.values():
        for field in data.get("fields", []):
            if field.get("type", "") == curr:
                field["type"] = new

            for bit_field in field.get("fields", []):
                if bit_field.get("type", "") == curr:
                    bit_field["type"] = new


def validate_enum_sharing(curr: dict[str, Any], new: dict[str, Any]) -> None:
    """Verify enum mapping integrity."""

    cmp1 = {
        k: v["value"]
        for k, v in sorted(
            curr["enum"].items(), key=lambda item: item[1]["value"]
        )
    }
    cmp2 = {
        k: v["value"]
        for k, v in sorted(
            new["enum"].items(), key=lambda item: item[1]["value"]
        )
    }
    assert cmp1 == cmp2, (cmp1, cmp2)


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

    # Eliminate redundant enums.
    to_add: EnumMap = {}
    to_remove = set()
    if output_dir.name in ENUM_FIXES:
        for mapped, pattern in ENUM_FIXES[output_dir.name].items():
            for name, data in enums.items():
                if re.search(pattern, name):
                    # Use first instance's data.
                    if mapped not in to_add:
                        to_add[mapped] = data
                    else:
                        validate_enum_sharing(to_add[mapped], data)
                    to_remove.add(name)
                    update_enums(structs, name, mapped)
    enums.update(to_add)
    for name in to_remove:
        del enums[name]

    # Fix up enum data (reserved words).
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
