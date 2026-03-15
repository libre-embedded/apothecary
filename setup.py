# =====================================
# generator=datazen
# version=3.2.4
# hash=cf7e8782c6f6031c1712c0400dcd158a
# =====================================

"""
apothecary - Package definition for distribution.
"""

# third-party
try:
    from setuptools_wrapper.setup import setup
except (ImportError, ModuleNotFoundError):
    from apothecary_bootstrap.setup import setup  # type: ignore

# internal
from apothecary import DESCRIPTION, PKG_NAME, VERSION

author_info = {
    "name": "Vaughn Kottler",
    "email": "vaughn@libre-embedded.com",
    "username": "vkottler",
}
pkg_info = {
    "name": PKG_NAME,
    "slug": PKG_NAME.replace("-", "_"),
    "version": VERSION,
    "description": DESCRIPTION,
    "versions": [
        "3.13",
    ],
}
setup(
    pkg_info,
    author_info,
)
