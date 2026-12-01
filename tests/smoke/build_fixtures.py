"""Check one buildable and one malformed synthetic PEP 517 project."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def main() -> None:
    fixtures = Path(__file__).resolve().parents[1] / "fixtures"
    with TemporaryDirectory(prefix="pkgflight-fixtures-") as directory:
        work = Path(directory)
        for name in ("good-pure", "broken-version"):
            source = work / name
            shutil.copytree(fixtures / name, source)
            output = work / f"{name}-dist"
            result = subprocess.run(
                [sys.executable, "-m", "build", "--outdir", str(output), str(source)],
                capture_output=True, text=True, timeout=120,
            )
            if name == "good-pure":
                assert result.returncode == 0, result.stdout + result.stderr
                assert {path.name for path in output.iterdir()} == {
                    "fixture_demo-0.2.0-py3-none-any.whl", "fixture_demo-0.2.0.tar.gz"
                }
            else:
                assert result.returncode != 0 and "pep440" in result.stdout + result.stderr, result
                assert not output.exists() or not list(output.iterdir())
            print(f"{name}: build exit {result.returncode}")


if __name__ == "__main__":
    main()
