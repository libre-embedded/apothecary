"""
A module defining libre-embedded related constants.
"""

# built-in
from os import sep
from pathlib import Path

ROOT = Path(sep)
LIBRE_STR = "libre-embedded"

LIBRE = ROOT.joinpath("opt", LIBRE_STR)

LIBRE_CONFIG = LIBRE.joinpath("config")
LIBRE_BIN = LIBRE.joinpath("bin")
LIBRE_MD = LIBRE.joinpath("md")
LIBRE_SRC = LIBRE.joinpath("src")
LIBRE_REPOS = LIBRE_SRC.joinpath(LIBRE_STR)
