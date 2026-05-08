"""Setup script for rulebook-processor."""

from setuptools import setup, find_packages

setup(
    name="rulebook-processor",
    version="0.1.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
)
