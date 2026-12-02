from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import PurePosixPath
from threading import Thread
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

import pytest

from pkgflight.adapters.indexes import (
    ReadbackState, RemoteError, RetryPolicy, TestPyPIReader, candidate_files,
    parse_testpypi_listing, readback_candidate,
)
from pkgflight.cli import main
from pkgflight.evidence.canonical import EvidenceError
from pkgflight.types import GateId, GateStatus


class MockReadback:
    index = "testpypi"
    scope = "mock"

    def __init__(self, origin):
        self.origin = origin

    def _get(self, path, timeout):
        try:
            with urlopen(self.origin + path, timeout=timeout) as response:
                return response.read()
        except HTTPError as error:
            error.close()
            raise RemoteError(error.code) from error
        except (URLError, TimeoutError) as error:
            raise RemoteError(None) from error

    def list_files(self, name, version, *, timeout):
        payload = self._get(f"/pypi/{name}/{version}/json", timeout)
        return parse_testpypi_listing(payload, name, version)

    def download(self, file, *, limit, timeout):
        return self._get("/download/" + PurePosixPath(urlsplit(file.url).path).name, timeout)


@contextmanager
def warehouse_mock(candidate, payloads):
    release = {"version": candidate.version, "rows": []}
    served = payloads.copy()
    requests = []
    for artifact in candidate.artifacts:
        release["rows"].append({
            "filename": artifact.filename, "size": artifact.size_bytes,
            "packagetype": "sdist" if artifact.role == "sdist" else "bdist_wheel", "yanked": False,
            "digests": {"sha256": artifact.sha256.removeprefix("sha256:")},
            "url": "https://test-files.pythonhosted.org/packages/fi/xture/" + artifact.filename,
        })

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            requests.append(self.path)
            if self.path == f"/pypi/{candidate.name}/{candidate.version}/json":
                content = json.dumps({"info": {"name": candidate.name, "version": release["version"]},
                                      "urls": release["rows"]}).encode()
            else:
                content = served.get(self.path.removeprefix("/download/"))
            if content is None:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield MockReadback(f"http://127.0.0.1:{server.server_port}"), release, served, requests
        finally:
            server.shutdown()
            thread.join(timeout=5)


def sealed_bundle(candidate_inputs, tmp_path, wheelhouse, capsys):
    root, plan, approval = candidate_inputs
    output = tmp_path / "candidate"
    assert main(["candidate", "--repo", str(root), "--plan", str(plan), "--plan-digest", approval,
                 "--wheelhouse", str(wheelhouse), "--repository", "https://example.invalid/fixture",
                 "--output", str(output), "--format=json"]) == 0
    identifier = json.loads(capsys.readouterr().out)["candidate_id"]
    candidate, payloads = candidate_files(output, identifier)
    return output, candidate, payloads


def test_registry_readback_uses_exact_downloads_and_declines_partial_or_changed_state(
    candidate_inputs, tmp_path, artifact_wheelhouse, capsys,
):
    root, candidate, payloads = sealed_bundle(candidate_inputs, tmp_path, artifact_wheelhouse, capsys)
    policy = RetryPolicy(backoff_seconds=0)
    date = datetime(2026, 12, 2, tzinfo=timezone.utc)
    with warehouse_mock(candidate, payloads) as (transport, release, served, requests):
        def verify():
            return readback_candidate(root, candidate.candidate_id, transport, retry=policy, observed_at=date)

        verified = verify()
        assert verified.state is ReadbackState.VERIFIED and verified.scope == "mock"
        assert verified.gate().gate_id is GateId.G13 and verified.gate().status is GateStatus.PASS
        assert [(item.filename, item.listed_sha256, item.downloaded_sha256, item.size_bytes)
                for item in verified.files] == [
            (item.filename, item.sha256, item.sha256, item.size_bytes) for item in candidate.artifacts
        ]
        assert requests == [f"/pypi/{candidate.name}/{candidate.version}/json",
                            *(f"/download/{item.filename}" for item in candidate.artifacts)]
        requests.clear()
        wheel = release["rows"].pop()
        partial = verify()
        assert partial.state is ReadbackState.STAGING_INCOMPLETE and partial.gate().status is GateStatus.SKIP
        assert len(requests) == 3 and not any(path.startswith("/download/") for path in requests)
        release["rows"].append(wheel)

        release["version"] = "0.1.9"
        stale = verify()
        assert stale.state is ReadbackState.CONFLICT and stale.reason_code == "remote_release_identity"
        release["version"] = candidate.version

        checksum = wheel["digests"]["sha256"]
        wheel["digests"]["sha256"] = "a" * 64
        assert verify().reason_code == "remote_file_conflict"
        wheel["digests"]["sha256"] = checksum
        name = wheel["filename"]
        body = served[name]
        served[name] = bytes([body[0] ^ 1]) + body[1:]
        changed = verify()
        assert changed.reason_code == "remote_raw_digest_mismatch" and changed.gate().status is GateStatus.FAIL
        assert changed.files[-1].downloaded_sha256 != changed.files[-1].listed_sha256


def test_live_reader_requires_explicit_authority():
    with pytest.raises(EvidenceError, match="live_index_authority_required"):
        TestPyPIReader(allow_live=False)
