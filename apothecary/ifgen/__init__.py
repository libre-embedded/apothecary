"""
A module implementing ifgen-related interfaces.
"""

# third-party
from ifgen.generation.interface import GenerateTask
from vcorelib.io.file_writer import IndentedFileWriter


def cpp_struct_receiver(
    task: GenerateTask, writer: IndentedFileWriter
) -> None:
    """Sample generator."""

    print(f"(test1) {task.name} {task.instance}")
    writer.cpp_comment("cpp impl")


def python_struct_receiver(
    task: GenerateTask, writer: IndentedFileWriter
) -> None:
    """Sample generator."""

    print(f"(test1) {task.name} {task.instance}")

    writer.empty()
    writer.write("# python impl")


def struct_messaging(task: GenerateTask) -> None:
    """Sample generator."""

    with task.boilerplate(json=False, parent_depth=2) as writer:
        if "receiver" in task.name:
            if task.is_cpp:
                cpp_struct_receiver(task, writer)
            elif task.is_python:
                python_struct_receiver(task, writer)
