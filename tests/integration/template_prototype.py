"""Exercise a pinned Copier template in a disposable repository and destination."""

from contextlib import chdir
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import venv

from copier import Settings, run_copy
from copier.errors import UnsafeTemplateError
import yaml


TEMPLATE = Path(__file__).resolve().parents[2] / "templates" / "pure-python"


def git(repository, *arguments):
    return subprocess.check_output(
        ["git", "-C", str(repository), *arguments], stderr=subprocess.STDOUT, text=True, timeout=15,
    ).strip()


def commit(repository):
    git(repository, "add", "--", ".")
    git(repository, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-m", "synthetic template")
    return git(repository, "rev-parse", "HEAD")


def render(repository, target, *, tag, expected, name="reviewed-fixture"):
    # These fixture guards exercise the prototype boundary without exposing a CLI apply command.
    if re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag) is None or re.fullmatch(
        r"[0-9a-f]{40}", expected
    ) is None:
        raise ValueError("an exact template tag and commit are required")
    if git(repository, "rev-parse", f"refs/tags/{tag}^{{commit}}") != expected:
        raise ValueError("template tag does not resolve to the reviewed commit")
    if target.is_symlink() or (target.exists() and (not target.is_dir() or any(target.iterdir()))):
        raise ValueError("destination must be a new or empty directory")
    with chdir(repository.parent):
        run_copy(
            repository.name, target, data={"distribution_name": name}, vcs_ref=expected,
            settings=Settings(trust=()), defaults=True, overwrite=False,
            unsafe=False, cleanup_on_error=True, quiet=True,
        )


def expect_error(expected, action, *, message=None):
    try:
        action()
    except expected as error:
        if message is not None:
            assert message in str(error)
        return
    raise AssertionError(f"{expected.__name__} was not raised")


def exercise(work):
    repository = work / "template-repo"
    shutil.copytree(TEMPLATE, repository)
    git(repository, "init", "--initial-branch=main", "--object-format=sha1")
    reviewed = commit(repository)
    tag = "v0.1.0"
    git(repository, "tag", tag, reviewed)

    target = work / "generated"
    render(repository, target, tag=tag, expected=reviewed)
    answers = yaml.safe_load((target / ".copier-answers.yml").read_text())
    assert answers["_commit"] == tag and answers["distribution_name"] == "reviewed-fixture"
    assert not Path(answers["_src_path"]).is_absolute()
    assert (target / "src" / "reviewed_fixture" / "__init__.py").is_file()
    for path in target.rglob("*"):
        if path.is_file():
            source = path.read_text()
            assert str(work) not in source and "id-token:" not in source
            assert "${{ secrets." not in source and "pypi-publish" not in source

    environment = work / "venv"
    venv.EnvBuilder(with_pip=True).create(environment)
    python = str(environment / "bin" / "python")
    config = {key: value for key, value in os.environ.items()
              if key not in {"PYTHONPATH", "PYTHONHOME"} and not key.startswith("PIP_")}
    config.update(
        PIP_CONFIG_FILE=os.devnull, PIP_NO_INDEX="1", PIP_NO_CACHE_DIR="1",
        PIP_FIND_LINKS=os.environ["PIP_FIND_LINKS"],
    )
    subprocess.run(
        [python, "-I", "-m", "pip", "install", str(target)], cwd=work, env=config, check=True, timeout=120,
    )
    subprocess.run(
        [python, "-I", "-m", "unittest", "discover", "-s", str(target / "tests")],
        cwd=work, env=config, check=True, timeout=30,
    )

    expect_error(ValueError, lambda: render(repository, work / "new", tag="", expected=reviewed))
    expect_error(ValueError, lambda: render(repository, target, tag=tag, expected=reviewed))
    expect_error(
        ValueError, lambda: render(repository, work / "unsafe-path", tag=tag, expected=reviewed, name="../escape"),
        message="Validation error for question 'distribution_name'",
    )
    assert not (work / "escape").exists()

    marker = work / "hook-executed"
    hook = json.dumps([sys.executable, "-c", "from pathlib import Path; Path(__import__('sys').argv[1]).touch()",
                       str(marker)])
    config_path = repository / "copier.yml"
    config_path.write_text(config_path.read_text() + f"\n_tasks:\n  - {hook}\n")
    tampered = commit(repository)
    git(repository, "tag", "v0.1.1", tampered)
    expect_error(UnsafeTemplateError, lambda: render(
        repository, work / "unsafe-hook", tag="v0.1.1", expected=tampered,
    ))
    git(repository, "tag", "--force", tag, tampered)
    expect_error(ValueError, lambda: render(repository, work / "moved-tag", tag=tag, expected=reviewed))
    assert not marker.exists()
    print("Pinned generation, clean install, unit smoke and all five refusal controls passed.")


if __name__ == "__main__":
    for variable in tuple(os.environ):
        if variable.startswith("GIT_"):
            del os.environ[variable]
    os.environ.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    with TemporaryDirectory(prefix="pkgflight-template-") as temporary:
        exercise(Path(temporary))
