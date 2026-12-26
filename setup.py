"""Package the emulator and legacy modules together. Metadata lives in pyproject.toml."""

from setuptools import find_packages, setup

setup(
    packages=find_packages(include=["wheelchair_bot*", "wheelchair_controller*"])
    + find_packages(where="src", include=["wheelchair", "wheelchair.*"]),
    package_dir={"wheelchair": "src/wheelchair"},
    py_modules=["main"],
)
