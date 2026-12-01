"""Compare a separate, same-environment build experiment for bit parity."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from zlib import ZLIB_RUNTIME_VERSION

from ..config import load_repository_policy
from .archives import ArchiveReceipt, inspect_pair
from .builder import BuildReceipt, build_artifacts


_ISOLATION_KEYS = frozenset({"HOME", "TMPDIR", "PIP_FIND_LINKS"})
_ATTRIBUTES = {
    "wheel": ("timestamp", "mode", "flags", "compression_method", "compressed_size", "extra", "comment"),
    "sdist": ("type", "mode", "mtime", "uid", "gid", "owner", "group", "pax_headers"),
}


@dataclass(frozen=True, slots=True)
class RebuildEnvironment:
    python: str
    platform: str
    frontend_version: str
    pip_version: str
    backend: str
    backend_version: str
    zlib_version: str
    wheelhouse: tuple[tuple[str, str], ...]
    argv: tuple[str, ...]
    environment: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class MemberDifference:
    path: str
    fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class DistributionComparison:
    kind: str
    first_sha256: str
    second_sha256: str
    changed_members: tuple[MemberDifference, ...]
    changed_archive_fields: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class RebuildComparison:
    source_commit: str
    source_tree_sha256: str
    subject_sha256: str
    environment: RebuildEnvironment
    distributions: tuple[DistributionComparison, ...]
    result: str

    @property
    def reproducible(self) -> bool:
        return self.result == "matching_bytes"


def _environment(build: BuildReceipt) -> RebuildEnvironment:
    return RebuildEnvironment(
        build.python, build.platform, build.frontend_version, build.pip_version,
        build.backend, build.backend_version, ZLIB_RUNTIME_VERSION, build.wheelhouse, build.argv[:-1],
        tuple((name, value) for name, value in build.environment if name not in _ISOLATION_KEYS),
    )


def _distribution(first: ArchiveReceipt, second: ArchiveReceipt) -> DistributionComparison:
    one = {member.path: member for member in first.members}
    two = {member.path: member for member in second.members}
    changed = []
    for name in sorted(one.keys() | two.keys()):
        if name not in one:
            changed.append(MemberDifference(name, ("added",)))
        elif name not in two:
            changed.append(MemberDifference(name, ("removed",)))
        else:
            left, right = one[name], two[name]
            fields = [key for key, a, b in zip(_ATTRIBUTES[first.kind], left.attributes, right.attributes, strict=True)
                      if a != b]
            if (left.size, left.hashes) != (right.size, right.hashes):
                fields.insert(0, "content")
            if left.directory != right.directory:
                fields.insert(0, "member_type")
            if fields:
                changed.append(MemberDifference(name, tuple(fields)))
    one_container, two_container = dict(first.container), dict(second.container)
    archive_fields = [key for key in sorted(one_container.keys() | two_container.keys())
                      if one_container.get(key) != two_container.get(key)]
    if first.order != second.order:
        archive_fields.append("member_order")
    if first.artifact_sha256 != second.artifact_sha256 and not (changed or archive_fields):
        archive_fields.append("container_encoding")
    return DistributionComparison(first.kind, first.artifact_sha256, second.artifact_sha256,
                                  tuple(changed), tuple(archive_fields))


def compare_rebuilds(first: BuildReceipt, second: BuildReceipt, settings: Mapping) -> RebuildComparison:
    environment = _environment(first)
    first_identity = (first.source_commit, first.source_tree_sha256, first.subject_sha256)
    second_identity = (second.source_commit, second.source_tree_sha256, second.subject_sha256)
    separate = all(dict(first.environment).get(name) and dict(second.environment).get(name)
                   and dict(first.environment)[name] != dict(second.environment)[name] for name in _ISOLATION_KEYS)
    comparisons = ()
    if (first_identity != second_identity or environment != _environment(second) or not separate
            or not dict(environment.environment).get("SOURCE_DATE_EPOCH")):
        result = "different_or_unpinned_inputs"
    else:
        one, two = inspect_pair(first, settings), inspect_pair(second, settings)
        if not all(archive.passed for archive in (*one, *two)):
            result = "unverified_archive"
        else:
            comparisons = tuple(_distribution(a, b) for a, b in zip(one, two, strict=True))
            result = ("matching_bytes" if all(pair.first_sha256 == pair.second_sha256 for pair in comparisons)
                      else "differing_bytes")
    return RebuildComparison(*first_identity, environment, comparisons, result)


def run_rebuild_experiment(
    root: Path, report: dict, wheelhouse: Path, *, approved: bool, source_date_epoch: int,
    frontend_version: str = "1.3.0", timeout_seconds: int = 120,
) -> RebuildComparison:
    """Build twice in new independent work areas and keep parity evidence separate."""
    settings = load_repository_policy(root).policy.settings["artifacts"]
    with TemporaryDirectory(prefix="pkgflight-rebuild-") as area:
        output = Path(area).resolve(strict=True)
        builds = tuple(
            build_artifacts(root, report, output / name, wheelhouse, approved=approved,
                            frontend_version=frontend_version, timeout_seconds=timeout_seconds,
                            source_date_epoch=source_date_epoch)
            for name in ("first", "second")
        )
        return compare_rebuilds(*builds, settings)
