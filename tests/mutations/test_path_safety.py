from concurrent.futures import ThreadPoolExecutor
import os

import pytest

from pkgflight.paths import (
    MAX_PATH_DEPTH,
    UnsafePathError,
    read_bytes,
    validate_paths,
    write_output,
)


def test_nested_read_leaves_source_bytes_untouched(tmp_path):
    nested = tmp_path / "src"
    nested.mkdir()
    path = nested / "demo.py"
    path.write_bytes(b"\x00contents\xff")
    assert validate_paths(["src/demo.py", "README.md"]) == ("README.md", "src/demo.py")
    assert read_bytes(tmp_path, "src/demo.py", max_bytes=10) == b"\x00contents\xff"
    assert path.read_bytes() == b"\x00contents\xff"
    with pytest.raises(UnsafePathError, match="read limit"):
        read_bytes(tmp_path, "src/demo.py", max_bytes=3)


@pytest.mark.parametrize("paths", (
    ["../outside"], ["/absolute"], ["C:alternate"], ["bad\0name"], ["src//demo.py"],
    ["src/demo.py", "src/demo.py"], ["DOCS/a", "docs/b"], ["a/" * MAX_PATH_DEPTH + "leaf"],
))
def test_conflicting_names_and_escapes_are_refused(paths):
    with pytest.raises(UnsafePathError):
        validate_paths(paths)


def test_no_follow_for_symlink_file_ancestor_and_hardlink(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    secret = outside / "secret.txt"
    secret.write_bytes(b"outside")
    source = tmp_path / "source"
    source.mkdir()
    (source / "link").symlink_to(secret)
    (source / "directory").symlink_to(outside, target_is_directory=True)
    os.link(secret, source / "hardlink")
    for path in ("link", "directory/secret.txt", "hardlink"):
        with pytest.raises((UnsafePathError, OSError)):
            read_bytes(source, path, max_bytes=32)
    assert secret.read_bytes() == b"outside"


def test_report_publication_refuses_existing_and_source_paths(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    protected = source / "pyproject.toml"
    protected.write_bytes(b"source")
    output = tmp_path / "report.json"
    write_output(output, source, b"first")
    with pytest.raises(FileExistsError):
        write_output(output, source, b"wrong")
    assert output.read_bytes() == b"first"
    write_output(output, source, b"second", replace=True)
    assert output.read_bytes() == b"second"
    with pytest.raises(UnsafePathError):
        write_output(protected, source, b"wrong", replace=True)
    alias = tmp_path / "alias"
    alias.symlink_to(source, target_is_directory=True)
    with pytest.raises(OSError):
        write_output(alias / protected.name, source, b"wrong", replace=True)
    assert protected.read_bytes() == b"source"
    assert not list(tmp_path.glob(".pkgflight-*.tmp"))


def test_concurrent_report_creation_has_one_winner(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    report = tmp_path / "report"

    def attempt(content):
        try:
            write_output(report, source, content)
        except FileExistsError:
            return None
        return content

    with ThreadPoolExecutor(max_workers=2) as pool:
        winners = [result for result in pool.map(attempt, (b"first", b"second")) if result]
    assert winners == [report.read_bytes()]
    assert not list(tmp_path.glob(".pkgflight-*.tmp"))
