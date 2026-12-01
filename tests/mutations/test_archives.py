import base64
import csv
import gzip
import hashlib
import io
import stat
import tarfile
import warnings
import zipfile

import pytest

from pkgflight.adapters.archives import archive_fact, inspect_archive
from pkgflight.adapters.builder import ArtifactFile
from pkgflight.gates.source import digest_bytes
from pkgflight.types import GateStatus


DIST_INFO = "fixture_demo-0.2.0.dist-info"
SDIST_ROOT = "fixture_demo-0.2.0"
SETTINGS = {
    "max_members": 40, "max_archive_bytes": 65536, "max_expanded_bytes": 65536,
    "forbidden_globs": ("**/private_notes.txt",), "required_files": ("fixture_demo/__init__.py",),
}
METADATA = b"Metadata-Version: 2.4\nName: fixture-demo\nVersion: 0.2.0\nRequires-Python: >=3.11\n\n"
WHEEL = b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n"


def artifact(path):
    data = path.read_bytes()
    return ArtifactFile(path, len(data), digest_bytes(data))


def wheel_fixture(path, *, extra=(), mutate_record=None, replace_metadata=None):
    files = [
        ("fixture_demo/__init__.py", b"# runtime"),
        (f"{DIST_INFO}/METADATA", METADATA if replace_metadata is None else replace_metadata),
        (f"{DIST_INFO}/WHEEL", WHEEL),
        *extra,
    ]
    rows = []
    for name, data in files:
        checksum = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        rows.append([name.filename if isinstance(name, zipfile.ZipInfo) else name, "sha256=" + checksum, str(len(data))])
    rows.append([f"{DIST_INFO}/RECORD", "", ""])
    if mutate_record is not None:
        mutate_record(rows)
    record = io.StringIO(newline="")
    csv.writer(record).writerows(rows)
    with warnings.catch_warnings(), zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as wheel:
        warnings.simplefilter("ignore", UserWarning)
        for name, data in files:
            wheel.writestr(name, data)
        wheel.writestr(f"{DIST_INFO}/RECORD", record.getvalue())
    return artifact(path)


def sdist_fixture(path, *, extra=(), metadata=METADATA):
    with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT) as sdist:
        for name, content in (("PKG-INFO", metadata), ("pyproject.toml", b"[project]\n"),
                              ("src/fixture_demo/__init__.py", b"# runtime"), *extra):
            if isinstance(name, tarfile.TarInfo):
                sdist.addfile(name)
                continue
            member = tarfile.TarInfo(f"{SDIST_ROOT}/{name}")
            member.size = len(content)
            sdist.addfile(member, io.BytesIO(content))
    return artifact(path)


def test_known_members_and_record_are_verified_without_extraction(tmp_path):
    wheel_file = wheel_fixture(tmp_path / "fixture_demo-0.2.0-py3-none-any.whl")
    sdist_file = sdist_fixture(tmp_path / f"{SDIST_ROOT}.tar.gz")
    wheel = inspect_archive(wheel_file, "wheel", SETTINGS)
    sdist = inspect_archive(sdist_file, "sdist", SETTINGS)
    assert wheel.issues == sdist.issues == ()
    assert {item.path for item in wheel.members} == {
        "fixture_demo/__init__.py", f"{DIST_INFO}/METADATA", f"{DIST_INFO}/RECORD", f"{DIST_INFO}/WHEEL",
    }
    assert {item.path for item in sdist.members} == {
        f"{SDIST_ROOT}/PKG-INFO", f"{SDIST_ROOT}/pyproject.toml", f"{SDIST_ROOT}/src/fixture_demo/__init__.py",
    }
    assert archive_fact((wheel, sdist)).status is GateStatus.PASS
    assert set(tmp_path.iterdir()) == {wheel_file.path, sdist_file.path}


def test_wheel_denies_traversal_duplicate_case_collision_and_private_path(tmp_path):
    extra = (
        ("../escaped.py", b"benign traversal fixture"),
        (f"{DIST_INFO}/METADATA", b"duplicate"),
        ("Fixture_Demo/other.py", b"collision"),
        ("fixture_demo/.env", b"synthetic private content"),
        ("fixture_demo/private_notes.txt", b"more synthetic private content"),
    )
    receipt = inspect_archive(wheel_fixture(tmp_path / "test.whl", extra=extra), "wheel", SETTINGS)
    assert {(issue.code, issue.member) for issue in receipt.issues}.issuperset({
        ("unsafe_path", "../escaped.py"), ("duplicate_path", f"{DIST_INFO}/METADATA"),
        ("case_collision", "Fixture_Demo/other.py"), ("forbidden_path", "fixture_demo/.env"),
        ("forbidden_path", "fixture_demo/private_notes.txt"),
    })
    assert "synthetic private content" not in repr(receipt)
    assert not (tmp_path.parent / "escaped.py").exists()


def test_dup_dist_info_and_zip_symlink_are_refused(tmp_path):
    link = zipfile.ZipInfo("fixture_demo/symlink")
    link.create_system = 3
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    wheel = wheel_fixture(tmp_path / "test.whl", extra=((link, b"../../../outside"), ("alien.dist-info/WHEEL", b"x")))
    denied = inspect_archive(wheel, "wheel", SETTINGS)
    assert ("unsupported_member_type", link.filename) in {(issue.code, issue.member) for issue in denied.issues}
    assert {issue.member for issue in denied.issues if issue.code == "dist_info_count"} == {
        DIST_INFO, "alien.dist-info",
    }


def test_tar_special_members_and_traversal_are_refused(tmp_path):
    extra = []
    for name, kind in (("symlink", tarfile.SYMTYPE), ("hardlink", tarfile.LNKTYPE), ("fifo", tarfile.FIFOTYPE)):
        member = tarfile.TarInfo(f"{SDIST_ROOT}/{name}")
        member.type = kind
        member.linkname = "../../outside"
        extra.append((member, b""))
    extra.append(("../escaped", b"synthetic"))
    receipt = inspect_archive(sdist_fixture(tmp_path / f"{SDIST_ROOT}.tar.gz", extra=extra), "sdist", SETTINGS)
    assert {issue.member for issue in receipt.issues if issue.code == "unsupported_member_type"} == {
        f"{SDIST_ROOT}/{name}" for name in ("symlink", "hardlink", "fifo")
    }
    assert ("unsafe_path", f"{SDIST_ROOT}/../escaped") in {(issue.code, issue.member) for issue in receipt.issues}


@pytest.mark.parametrize("kind", ["wheel", "sdist"])
def test_expansion_is_bounded_before_reading_oversized_member(tmp_path, kind):
    fixture = wheel_fixture if kind == "wheel" else sdist_fixture
    target = tmp_path / ("test.whl" if kind == "wheel" else f"{SDIST_ROOT}.tar.gz")
    compressed = fixture(target, extra=(("fixture_demo/too-large", b"x" * (2 ** 20)),))
    assert compressed.size < SETTINGS["max_archive_bytes"]
    receipt = inspect_archive(compressed, kind, SETTINGS)
    assert any(issue.code == "expanded_limit" for issue in receipt.issues)


def test_member_bound_and_invalid_record_and_file_tamper(tmp_path):
    wheel = wheel_fixture(tmp_path / "test.whl", mutate_record=lambda rows: rows[0].__setitem__(2, "0"))
    record = inspect_archive(wheel, "wheel", SETTINGS)
    assert any(issue.code == "record_integrity" for issue in record.issues)
    count = inspect_archive(wheel, "wheel", SETTINGS | {"max_members": 2})
    assert [issue.code for issue in count.issues] == ["member_limit"]
    wheel.path.write_bytes(b"changed")
    assert [issue.code for issue in inspect_archive(wheel, "wheel", SETTINGS).issues] == [
        "artifact_unreadable_or_changed",
    ]


def test_sdist_rejects_hidden_trailer(tmp_path):
    sdist = sdist_fixture(tmp_path / f"{SDIST_ROOT}.tar.gz")
    with sdist.path.open("ab") as stream:
        stream.write(gzip.compress(b"hidden data"))
    receipt = inspect_archive(artifact(sdist.path), "sdist", SETTINGS)
    assert [issue.code for issue in receipt.issues] == ["tar_trailing_data"]
