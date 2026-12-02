"""Record an offline candidate attempt in its exclusively claimed output."""

from contextlib import contextmanager
from pathlib import Path
import re
import signal
from threading import current_thread, main_thread

from ..paths import create_output_directory, write_output
from ..types import DecisionStatus, require_digest
from .canonical import EvidenceError, canonical_bytes, read_json


RUN_PATH = "run.json"
RUN_SCHEMA = "pkgflight-candidate-run/v1"
PHASES = ("source", "build", "archives", "installs", "seal", "verify", "publish_bundle")


def read_run(payload: bytes) -> dict:
    document = read_json(payload, require_canonical=True)
    if set(document) != {"schema_version", "status", "source_commit", "plan_sha256", "candidate_id",
                         "exit_code", "signal", "steps"} or document["schema_version"] != RUN_SCHEMA:
        raise EvidenceError("invalid_candidate_run")
    status, commit = document["status"], document["source_commit"]
    if (not isinstance(status, str) or status not in {"QUALIFIED", "INCOMPLETE"}
            or (commit is not None and (not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit)))):
        raise EvidenceError("invalid_candidate_run")
    require_digest(document["plan_sha256"])
    if document["candidate_id"] is not None:
        require_digest(document["candidate_id"])
    steps = document["steps"]
    if not isinstance(steps, list) or not 1 <= len(steps) <= len(PHASES):
        raise EvidenceError("invalid_candidate_run")
    for phase, step in zip(PHASES, steps):
        if type(step) is not dict or set(step) != {"phase", "exit_code"} or step["phase"] != phase:
            raise EvidenceError("invalid_candidate_run")
    for value in (document["exit_code"], document["signal"], *(step["exit_code"] for step in steps)):
        if value is not None and (type(value) is not int or not 0 <= value < 256):
            raise EvidenceError("invalid_candidate_run")
    if status == "QUALIFIED" and (document["candidate_id"] is None or len(steps) != len(PHASES)
                                  or document["exit_code"] != 0 or any(step["exit_code"] != 0 for step in steps)):
        raise EvidenceError("invalid_candidate_run")
    return document


class InterruptedCandidate(KeyboardInterrupt):
    def __init__(self, signum: int) -> None:
        self.signum = signum


@contextmanager
def candidate_signals():
    if current_thread() is not main_thread():
        yield
        return

    def stop(signum, _frame):
        raise InterruptedCandidate(signum)

    previous = signal.signal(signal.SIGTERM, stop)
    try:
        yield
    finally:
        signal.signal(signal.SIGTERM, previous)


class CandidateAttempt:
    def __init__(self, root: Path, output: Path, *, commit: str | None, plan_sha256: str) -> None:
        self.root = root
        self.output = output
        self.document = {
            "schema_version": RUN_SCHEMA, "status": DecisionStatus.INCOMPLETE.value,
            "source_commit": commit, "plan_sha256": plan_sha256, "candidate_id": None,
            "exit_code": None, "signal": None, "steps": [{"phase": "source", "exit_code": None}],
        }
        create_output_directory(output, root)
        self._save(replace=False)

    def _save(self, *, replace: bool = True) -> None:
        write_output(self.output / RUN_PATH, self.root, canonical_bytes(self.document), replace=replace)

    def enter(self, phase: str) -> None:
        self.document["steps"][-1]["exit_code"] = 0
        self.document["steps"].append({"phase": phase, "exit_code": None})
        self._save()

    def fail(self, code: int, *, signum: int | None = None) -> None:
        self.document.update(exit_code=code, signal=signum)
        self.document["steps"][-1]["exit_code"] = code
        self._save()

    def complete(self, candidate_id: str) -> None:
        self.document.update(status=DecisionStatus.QUALIFIED.value, exit_code=0, candidate_id=candidate_id)
        self.document["steps"][-1]["exit_code"] = 0
        self._save()
