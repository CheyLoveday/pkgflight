from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from threading import Thread
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from pkgflight.adapters.indexes import (
    IndexFile, RemoteError, RetryPolicy, StagingGrant, StagingState, candidate_files, stage_candidate,
)
from pkgflight.cli import main
from pkgflight.evidence.manifest import digest


@contextmanager
def index_server():
    files, requests, errors = {}, [], {}
    accepted_errors = set()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, body=b""):
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            requests.append(("GET", self.path))
            assert self.path == "/fixture-demo/0.2.0"
            rows = [{"filename": name, "sha256": digest(data), "size_bytes": len(data)}
                    for name, data in sorted(files.items())]
            self.reply(200, json.dumps(rows).encode())

        def do_POST(self):
            name = self.path.removeprefix("/upload/")
            requests.append(("POST", name))
            data = self.rfile.read(int(self.headers["Content-Length"]))
            if self.headers.get("X-Synthetic-Authority") != "test-only":
                self.reply(403)
                return
            status = errors.get(name, 201)
            if status == 201 or name in accepted_errors:
                files.setdefault(name, data)
            self.reply(status)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield MockTransport(f"http://127.0.0.1:{server.server_port}"), files, requests, errors, accepted_errors
        finally:
            server.shutdown()
            thread.join(timeout=5)


class MockTransport:
    index = "testpypi"

    def __init__(self, endpoint):
        self.endpoint = endpoint

    def _call(self, path, timeout, data=None):
        request = Request(self.endpoint + path, data=data, headers={"X-Synthetic-Authority": "test-only"})
        try:
            with urlopen(request, timeout=timeout) as response:
                return response.read()
        except HTTPError as error:
            error.close()
            raise RemoteError(error.code) from error
        except (URLError, TimeoutError) as error:
            raise RemoteError(None) from error

    def list_files(self, name, version, *, timeout):
        return tuple(IndexFile(**row) for row in json.loads(self._call(f"/{name}/{version}", timeout)))

    def upload(self, artifact, data, *, timeout):
        self._call(f"/upload/{artifact.filename}", timeout, data)


def test_mock_stages_exact_files_and_reconciles_refusals(
    candidate_inputs, tmp_path, artifact_wheelhouse, capsys,
):
    source, plan, approval = candidate_inputs
    output = tmp_path / "candidate"
    assert main(["candidate", "--repo", str(source), "--plan", str(plan), "--plan-digest", approval,
                 "--wheelhouse", str(artifact_wheelhouse), "--repository", "https://example.invalid/fixture",
                 "--output", str(output), "--format=json"]) == 0
    identifier = json.loads(capsys.readouterr().out)["candidate_id"]
    candidate, expected = candidate_files(output, identifier)
    sdist, wheel = candidate.artifacts
    grant = StagingGrant(identifier, "123", True)
    policy = RetryPolicy(backoff_seconds=0)

    with index_server() as (transport, files, requests, errors, accepted):
        def stage(service_grant=grant):
            return stage_candidate(output, identifier, transport, service_grant, retry=policy)

        assert stage(None).state is StagingState.FORBIDDEN and not requests
        received = stage()
        assert received.state is StagingState.OBSERVED and files == expected
        assert {(row.filename, row.sha256) for row in received.observed} == {
            (item.filename, item.sha256) for item in candidate.artifacts
        }
        posts = [row for row in requests if row[0] == "POST"]
        assert stage().state is StagingState.OBSERVED
        assert [row for row in requests if row[0] == "POST"] == posts and len(posts) == 2

        files.clear()
        requests.clear()
        errors[sdist.filename] = 409
        assert stage().state is StagingState.CONFLICT and not files
        errors.clear()
        errors[wheel.filename] = 403
        partial = stage()
        assert partial.state is StagingState.STAGING_INCOMPLETE
        assert partial.acknowledged == (sdist.filename,) and set(files) == {sdist.filename}

        files.clear()
        requests.clear()
        errors.clear()
        errors[sdist.filename] = 429
        exhausted = stage()
        assert exhausted.state is StagingState.STAGING_INCOMPLETE and exhausted.reason_code == "retry_exhausted"
        assert exhausted.attempts == 3 and requests.count(("POST", sdist.filename)) == 2
        errors[sdist.filename] = 503
        accepted.add(sdist.filename)
        requests.clear()
        assert stage().state is StagingState.OBSERVED
        assert requests.count(("POST", sdist.filename)) == 1 and files == expected

        files[wheel.filename] = b"wrong remote bytes"
        assert stage().state is StagingState.CONFLICT
        requests.clear()
        (output / "artifacts" / wheel.filename).write_bytes(b"wrong sealed bytes")
        assert stage().state is StagingState.FAILED and not requests
