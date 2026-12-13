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


def _run(argv, env):
    """Run an installer; its output is decoded as UTF-8 whatever the locale (cp1252 on Windows)."""
    return subprocess.run(argv, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          stdin=subprocess.DEVNULL, timeout=300)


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
        r = _run(["sh", str(script)], env)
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
    (a / "typeset" / "keep.txt").write_text("mine", encoding="utf-8")
    r = _run(["sh", str(ROOT / "install" / "install.sh")], _env(home, [a]))
    assert r.returncode == 0, r.stdout + r.stderr
    assert (a / "typeset").is_symlink()
    baks = list(a.glob("typeset.bak-*"))
    assert len(baks) == 1 and (baks[0] / "keep.txt").read_text(encoding="utf-8") == "mine"


@pytest.mark.skipif(sys.platform != "win32" or shutil.which("pwsh") is None,
                    reason="junctions need Windows and pwsh")
def test_install_ps1(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    env = _env(home, [a])
    for _ in range(2):
        r = _run(["pwsh", "-NoProfile", "-File", str(ROOT / "install" / "install.ps1")], env)
        assert r.returncode == 0, r.stdout + r.stderr
        assert (a / "typeset").exists()
        assert (a / "typeset").resolve() == home.resolve()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX installer")
def test_install_sh_links_even_if_pip_fails(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    fake = tmp_path / "fakepython"
    fake.write_text('#!/bin/sh\n[ "$1" = "-m" ] && [ "$2" = "pip" ] && { echo "externally-managed-environment" >&2; exit 1; }\n'
                    'exec "%s" "$@"\n' % sys.executable, encoding="utf-8")
    fake.chmod(0o755)
    env = _env(home, [a])
    env.pop("TYPESET_SKIP_PIP")
    env["PYTHON"] = str(fake)
    r = _run(["sh", str(ROOT / "install" / "install.sh")], env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "pip install failed" in r.stderr
    assert (a / "typeset").resolve() == home.resolve()


def _fake(path, body):
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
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
    r = _run(["sh", str(ROOT / "install" / "install.sh")], env)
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
    r = _run(["sh", str(ROOT / "install" / "install.sh")], env)
    assert r.returncode != 0
    assert (a / "typeset").resolve() == home.resolve()
    assert "Install for me only" in r.stderr and "python.org" in r.stderr


def test_install_ps1_probes_python():
    text = (ROOT / "install" / "install.ps1").read_text(encoding="utf-8")
    assert "--version" in text and "WindowsApps" in text and "Install for me only" in text


_WINDOWS_PYTHONS = ("python.exe", "python3.exe", "py.exe")


def _path_without_python(path: str, shims: Path) -> str:
    """PATH with `shims` first and every folder holding a Windows Python (or the py launcher) removed.

    The shims (python/python3/py .cmd files that exit 9) stand in for a Microsoft Store stub; dropping
    the real Python folders means no candidate can succeed, wherever PowerShell looks.
    """
    keep = [d for d in path.split(os.pathsep)
            if d and not any(os.path.lexists(Path(d) / exe) for exe in _WINDOWS_PYTHONS)]  # lexists: Store aliases
    return os.pathsep.join([str(shims), *keep])


def _broken_python_shims(directory: Path) -> Path:
    directory.mkdir()
    for name in ("python", "python3", "py"):
        (directory / f"{name}.cmd").write_text("@echo Python was not found 1>&2\r\n@exit /b 9\r\n",
                                               encoding="ascii")
    return directory


def test_path_without_python_drops_python_folders(tmp_path):
    py, launcher, git = tmp_path / "Python312", tmp_path / "Windows", tmp_path / "Git" / "cmd"
    for d, exe in ((py, "python.exe"), (launcher, "py.exe"), (git, "git.exe")):
        d.mkdir(parents=True)
        (d / exe).write_bytes(b"")
    shims = _broken_python_shims(tmp_path / "shims")
    out = _path_without_python(os.pathsep.join([str(py), str(git), "", str(launcher)]), shims).split(os.pathsep)
    assert out == [str(shims), str(git)]
    assert sorted(p.name for p in shims.iterdir()) == ["py.cmd", "python.cmd", "python3.cmd"]


@pytest.mark.skipif(sys.platform != "win32" or shutil.which("pwsh") is None, reason="needs Windows and pwsh")
def test_install_ps1_without_working_python_links_then_fails(tmp_path):
    home = _clone(tmp_path)
    a = tmp_path / "skills"
    env = _env(home, [a])
    pwsh = shutil.which("pwsh")  # resolved now: Windows looks up argv[0] on the parent's PATH, not env's
    env["PATH"] = _path_without_python(env.get("PATH", ""), _broken_python_shims(tmp_path / "shims"))
    if shutil.which("git", path=env["PATH"]) is None:
        pytest.skip("git shares a folder with Python on this machine")
    env["PYTHON"] = str(tmp_path / "no-such-python.exe")
    r = _run([pwsh, "-NoProfile", "-File", str(ROOT / "install" / "install.ps1")], env)
    assert r.returncode != 0, r.stdout + r.stderr
    assert (a / "typeset").exists()
    assert "Install for me only" in r.stdout + r.stderr
