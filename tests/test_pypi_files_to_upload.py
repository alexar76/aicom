"""An upload that stopped between its two files is finished by running it again (aimarket-mcp 0.7.2, 2026-12-27).

The wheel had arrived, the sdist had not, and every repeat stopped on the wheel with "400 Bad Request". Offline.
"""

from __future__ import annotations

import importlib.util
import io
import json
import tarfile
import urllib.error
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "pypi_files_to_upload.py"
WHEEL, SDIST = "demo_pkg-1.0-py3-none-any.whl", "demo_pkg-1.0.tar.gz"


def _wheel(code: str, year: int) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr(zipfile.ZipInfo("demo_pkg/__init__.py", (year, 1, 1, 0, 0, 0)), code)
    return out.getvalue()


def _sdist(code: str, mtime: int) -> bytes:
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:gz") as archive:
        info = tarfile.TarInfo("demo_pkg-1.0/demo_pkg/__init__.py")
        info.size, info.mtime = len(code), mtime
        archive.addfile(info, io.BytesIO(code.encode()))
    return out.getvalue()


@pytest.fixture
def run(tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("pypi_files_to_upload", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / WHEEL).write_bytes(_wheel("A = 1\n", 2026))
    (tmp_path / SDIST).write_bytes(_sdist("A = 1\n", 2000))

    def go(on_pypi: dict[str, bytes] | Exception):
        def fetch(url: str) -> bytes:
            if isinstance(on_pypi, Exception):
                raise on_pypi
            if url == "https://pypi.org/pypi/demo-pkg/1.0/json":
                return json.dumps({"urls": [{"filename": n, "url": f"https://files/{n}"} for n in on_pypi]}).encode()
            return on_pypi[url.removeprefix("https://files/")]

        monkeypatch.setattr(module, "fetch", fetch)
        code = module.main(["https://pypi.org", str(tmp_path / WHEEL), str(tmp_path / SDIST)])
        out = capsys.readouterr()
        return code, [Path(line).name for line in out.out.split()], out.err

    return go


def test_only_the_file_that_did_not_arrive_is_uploaded(run) -> None:
    rebuilt_earlier = _wheel("A = 1\n", 2025)  # same contents, other timestamps: another file for PyPI
    assert run({WHEEL: rebuilt_earlier})[:2] == (0, [SDIST])


def test_a_complete_version_needs_nothing(run) -> None:
    assert run({WHEEL: _wheel("A = 1\n", 2025), SDIST: _sdist("A = 1\n", 1)})[:2] == (0, [])


@pytest.mark.parametrize("on_pypi", [{WHEEL: _wheel("A = 2\n", 2026)}, {SDIST: _sdist("A = 2\n", 2000)}])
def test_other_contents_under_the_same_version_stop_the_upload(run, on_pypi) -> None:
    code, needed, err = run(on_pypi)
    assert (code, needed) == (1, [])
    assert "with other contents" in err and "Bump 'version'" in err


def test_a_new_version_uploads_both(run) -> None:
    assert run(urllib.error.HTTPError("u", 404, "Not Found", {}, None))[:2] == (0, [WHEEL, SDIST])


@pytest.mark.parametrize("failure", [urllib.error.HTTPError("u", 503, "x", {}, None), urllib.error.URLError("down")])
def test_no_answer_is_not_taken_for_a_new_version(run, failure) -> None:
    code, needed, err = run(failure)
    assert (code, needed) == (2, []) and "could not compare" in err


def test_the_publisher_uploads_what_this_prints_and_nothing_else() -> None:
    text = (ROOT / "scripts" / "publish_pypi.sh").read_text(encoding="utf-8")
    upload = text.split("-m twine upload", 1)[1].split("\n\n", 1)[0]
    assert '"${upload[@]}"' in upload and "dist/*" not in upload
    assert text.index("pypi_files_to_upload.py") > text.index("== Secret gate ==")
