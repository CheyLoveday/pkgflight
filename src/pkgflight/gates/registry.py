"""The ordered v1 gate registry."""

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType

from ..types import GateId


class SubjectKind(StrEnum):
    POLICY = "policy"
    SOURCE = "source"
    EXECUTION = "execution"
    BUILD = "build"
    ARTIFACT = "artifact"
    CANDIDATE = "candidate"
    REGISTRY = "registry"
    APPROVAL = "approval"


@dataclass(frozen=True, slots=True)
class GateRule:
    revision: str
    subject_kind: SubjectKind
    dependencies: tuple[GateId, ...]
    milestone: str
    hard_blocking: bool


def _rule(kind: SubjectKind, milestone: str, *dependencies: GateId) -> GateRule:
    return GateRule("1", kind, dependencies, milestone, True)


RULES = MappingProxyType({
    GateId.G00: _rule(SubjectKind.POLICY, "M1"),
    GateId.G01: _rule(SubjectKind.SOURCE, "M1", GateId.G00),
    GateId.G02: _rule(SubjectKind.SOURCE, "M1", GateId.G00),
    GateId.G03: _rule(SubjectKind.SOURCE, "M1", GateId.G00),
    GateId.G04: _rule(SubjectKind.EXECUTION, "M1", GateId.G01, GateId.G02, GateId.G03),
    GateId.G05: _rule(SubjectKind.BUILD, "M2", GateId.G04),
    GateId.G06: _rule(SubjectKind.BUILD, "M2", GateId.G05),
    GateId.G07: _rule(SubjectKind.ARTIFACT, "M2", GateId.G06),
    GateId.G08: _rule(SubjectKind.ARTIFACT, "M2", GateId.G07),
    GateId.G09: _rule(SubjectKind.ARTIFACT, "M2", GateId.G07),
    GateId.G10: _rule(SubjectKind.EXECUTION, "M2", GateId.G07),
    GateId.G11: _rule(SubjectKind.CANDIDATE, "M2", GateId.G08, GateId.G09, GateId.G10),
    GateId.G12: _rule(SubjectKind.CANDIDATE, "M2", GateId.G11),
    GateId.G13: _rule(SubjectKind.REGISTRY, "M3", GateId.G12),
    GateId.G14: _rule(SubjectKind.APPROVAL, "M3", GateId.G13),
    GateId.G15: _rule(SubjectKind.REGISTRY, "M3", GateId.G14),
})
