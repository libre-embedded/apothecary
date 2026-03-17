# =====================================
# generator=datazen
# version=3.2.4
# hash=2b6ba5342b903159c1eca5fadbf8f55d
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
    "name": "Libre Embedded",
    "email": "vaughn@libre-embedded.com",
    "username": "libre-embedded",
}
pkg_info = {
    "name": PKG_NAME,
    "slug": PKG_NAME.replace("-", "_"),
    "version": VERSION,
    "description": DESCRIPTION,
    "versions": [
        "3.13",
        "3.14",
        "3.13",
    ],
}
setup(
    pkg_info,
    author_info,
)
