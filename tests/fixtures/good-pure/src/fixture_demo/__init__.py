"""A synthetic pure-Python package used by PkgFlight tests."""

from pathlib import Path
import os


if marker := os.environ.get("PKGFLIGHT_TEST_MARKER"):
    Path(marker).write_text("fixture was imported", encoding="utf-8")


def main():
    print("fixture-demo")
