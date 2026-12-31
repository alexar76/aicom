"""The mirror check runs from the clean copy a release is made in (it stopped there for want of a .venv, 2026-12-27)."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location("check_release_mirror", ROOT / "scripts" / "check_release_mirror.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=cwd, check=True,
                   capture_output=True)


def _python(folder: Path) -> Path:
    path = folder / ".venv" / "bin" / "python"
    path.parent.mkdir(parents=True)
    path.write_text("")
    return path


@pytest.fixture
def checkout(tmp_path: Path) -> tuple[Path, Path]:
    main, copy = tmp_path / "aicom", tmp_path / "copy"
    main.mkdir()
    _git("init", "-q", "-b", "main", cwd=main)
    _git("commit", "-q", "--allow-empty", "-m", "x", cwd=main)
    _git("worktree", "add", "-q", "--detach", str(copy), cwd=main)
    return main, copy


def test_a_clean_copy_uses_the_main_checkouts_environment(checkout: tuple[Path, Path]) -> None:
    main, copy = checkout
    python = _python(main)
    assert _module().venv_python(copy).resolve() == python.resolve()


def test_the_copys_own_environment_comes_first(checkout: tuple[Path, Path]) -> None:
    main, copy = checkout
    _python(main)
    own = _python(copy)
    assert _module().venv_python(copy).resolve() == own.resolve()


def test_without_any_environment_it_says_so(checkout: tuple[Path, Path]) -> None:
    with pytest.raises(SystemExit, match="no .venv in"):
        _module().venv_python(checkout[1])
