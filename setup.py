# =====================================
# generator=datazen
# version=3.2.3
# hash=b90b094bb6862dea55ce2265d1fd1481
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
        "3.12",
    ],
}
setup(
    pkg_info,
    author_info,
)
