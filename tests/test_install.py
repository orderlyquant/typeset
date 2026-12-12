import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _clone(tmp_path):
    home = tmp_path / "home"
    subprocess.run(["git", "clone", "-q", str(ROOT), str(home)], check=True)
    return home


def _env(home, skill_dirs):
    env = dict(os.environ)
    env.update(TYPESET_HOME=str(home), TYPESET_SKILL_DIRS=os.pathsep.join(str(d) for d in skill_dirs),
               TYPESET_SKIP_PIP="1")
    return env


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX installer")
def test_install_sh(tmp_path):
    home = _clone(tmp_path)
    a, b = tmp_path / "claude-skills", tmp_path / "agents-skills"
    env = _env(home, [a, b])
    script = ROOT / "install" / "install.sh"
    for _ in range(2):
        r = subprocess.run(["sh", str(script)], env=env, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        for d in (a, b):
            assert (d / "typeset").is_symlink()
            assert (d / "typeset").resolve() == home.resolve()
    assert not list(a.glob("typeset.bak-*"))


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX installer")
def test_install_sh_backs_up_real_directory(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    (a / "typeset").mkdir(parents=True)
    (a / "typeset" / "keep.txt").write_text("mine")
    r = subprocess.run(["sh", str(ROOT / "install" / "install.sh")], env=_env(home, [a]),
                       capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (a / "typeset").is_symlink()
    baks = list(a.glob("typeset.bak-*"))
    assert len(baks) == 1 and (baks[0] / "keep.txt").read_text() == "mine"


@pytest.mark.skipif(sys.platform != "win32" or shutil.which("pwsh") is None,
                    reason="junctions need Windows and pwsh")
def test_install_ps1(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    env = _env(home, [a])
    for _ in range(2):
        r = subprocess.run(["pwsh", "-NoProfile", "-File", str(ROOT / "install" / "install.ps1")],
                           env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
        assert r.returncode == 0, r.stdout + r.stderr
        assert (a / "typeset").exists()
        assert (a / "typeset").resolve() == home.resolve()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX installer")
def test_install_sh_links_even_if_pip_fails(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    fake = tmp_path / "fakepython"
    fake.write_text('#!/bin/sh\n[ "$1" = "-m" ] && [ "$2" = "pip" ] && { echo "externally-managed-environment" >&2; exit 1; }\n'
                    'exec "%s" "$@"\n' % sys.executable)
    fake.chmod(0o755)
    env = _env(home, [a])
    env.pop("TYPESET_SKIP_PIP")
    env["PYTHON"] = str(fake)
    r = subprocess.run(["sh", str(ROOT / "install" / "install.sh")], env=env, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "pip install failed" in r.stderr
    assert (a / "typeset").resolve() == home.resolve()


def _fake(path, body):
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX installer")
def test_install_sh_skips_python_that_fails_version(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    fakes = tmp_path / "fakes"
    fakes.mkdir()
    _fake(fakes / "python3", 'echo "Python was not found" >&2; exit 9\n')
    _fake(fakes / "python", 'exec "%s" "$@"\n' % sys.executable)
    env = _env(home, [a])
    env["PATH"] = str(fakes) + os.pathsep + env["PATH"]
    env.pop("PYTHON", None)
    r = subprocess.run(["sh", str(ROOT / "install" / "install.sh")], env=env, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (a / "typeset").resolve() == home.resolve()
    assert "Engines" in r.stdout  # doctor ran with the working interpreter


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX installer")
def test_install_sh_without_working_python_links_then_fails(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    fakes = tmp_path / "fakes"
    fakes.mkdir()
    for name in ("python3", "python"):
        _fake(fakes / name, "exit 9\n")  # shadow any real Python on PATH
    env = _env(home, [a])
    env["PATH"] = str(fakes) + os.pathsep + env["PATH"]
    env.pop("PYTHON", None)
    r = subprocess.run(["sh", str(ROOT / "install" / "install.sh")], env=env, capture_output=True, text=True,
                       stdin=subprocess.DEVNULL, timeout=300)
    assert r.returncode != 0
    assert (a / "typeset").resolve() == home.resolve()
    assert "Install for me only" in r.stderr and "python.org" in r.stderr


def test_install_ps1_probes_python():
    text = (ROOT / "install" / "install.ps1").read_text(encoding="utf-8")
    assert "--version" in text and "WindowsApps" in text and "Install for me only" in text


@pytest.mark.skipif(sys.platform != "win32" or shutil.which("pwsh") is None, reason="needs Windows and pwsh")
def test_install_ps1_without_working_python_links_then_fails(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    env = _env(home, [a])
    env["PYTHON"] = str(tmp_path / "no-such-python.exe")
    r = subprocess.run(["pwsh", "-NoProfile", "-File", str(ROOT / "install" / "install.ps1")],
                       env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=300)
    assert r.returncode != 0
    assert (a / "typeset").exists()
    assert "Install for me only" in r.stdout + r.stderr
