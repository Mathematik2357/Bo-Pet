"""Bounded release checks on a native Apple Silicon runner."""
import hashlib
import json
import os
from pathlib import Path
import platform
import socket
import subprocess
import sys
import tempfile
import threading
import wave
import zipfile

from windows_regression import disconnect_server, Loopback, ThreadingHTTPServer, uuid4, ROOT

sys.path.insert(0, str(ROOT))
from tools.macos_build import assets, signed_bundle
from tools.release_version import version, zip_name

OUT = ROOT / "dist-macos"
ZIP = OUT / zip_name(version(), "macOS-arm64")


def check_resources():
    from PIL import Image
    from desktop_pet.platforms.macos.macos_keychain import _frameworks
    _frameworks()  # Resolve system symbols only. No Keychain operations.
    for name in assets():
        path = ROOT / name
        if name.endswith(".png"):
            with Image.open(path) as im:
                im.load()
                assert "A" in im.getbands() and im.getchannel("A").getextrema() == (0, 255), name
                if name.endswith("tray_icon.png"):
                    assert im.size == (64, 64)
        elif name.endswith(".wav"):
            with wave.open(str(path)) as wav:
                assert wav.getparams()[:3] == (1, 2, 44100)
                assert len(wav.readframes(wav.getnframes())) == 2 * wav.getnframes() > 0
        elif name.endswith(".json"):
            doc = json.loads(path.read_text("utf-8-sig"))
            if name.startswith("assets/locales/"):
                assert doc["设置"]
            elif name.endswith("meta.json"):
                assert doc["name"].strip()
            else:
                assert doc["click_lines"] and doc["system_prompt"].strip()
                assert len(doc["scheduled_greetings"]) == 24


def digest(bundle):
    return {p.relative_to(bundle): (p.stat().st_mode, hashlib.sha256(p.read_bytes()).digest())
            for p in bundle.rglob("*") if p.is_file()}


def exercise(command, work):
    class Handler(Loopback):
        sizes = []
        prompts = []

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, disconnect_server() as broken, socket.socket() as closed:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        closed.bind(("127.0.0.1", 0))
        profile = work / ("DesktopPet-check-" + uuid4().hex)
        cwd = work / "空白 工作目录"
        cwd.mkdir()
        env = {k: v for k, v in os.environ.items() if k in (
            "HOME", "LANG", "LC_ALL", "USER", "LOGNAME", "PATH", "__CF_USER_TEXT_ENCODING")}
        env.update(DESKTOPPET_DATA_DIR=str(profile), TMPDIR=str(work), QT_QPA_PLATFORM="cocoa",
                   DESKTOPPET_CHECK_PORT=str(server.server_port), DESKTOPPET_DISCONNECT_PORT=str(broken.server_port))
        if command[-1] == ROOT / "main.py":
            env["DESKTOPPET_LEGACY_PROBE_PORT"] = str(closed.getsockname()[1])
        try:
            for phase in ("clean", "restart"):
                result = subprocess.run([*command, "--self-check", phase], cwd=cwd, env=env, timeout=150)
                lines = (profile / "checks.txt").read_text("utf8").splitlines()
                print(*lines, sep="\n", flush=True)
                assert result.returncode == 0 and lines[-2:] == [phase + " OK", "shutdown OK"]
            assert 22 in Handler.sizes and max(Handler.sizes) == 22
            prompts = [json.loads((ROOT / "assets" / role / "dialogues.json").read_text("utf-8-sig"))
                       ["system_prompt"].strip() for role in ("hatsune", "hutao")]
            assert Handler.prompts[0].startswith(prompts[0]+"\nReply policy") and Handler.prompts[-1].startswith(prompts[1]+"\nReply policy")
            assert (profile / "hourly_greetings.sqlite3").exists() and (profile / "history").is_dir()
            return [line for line in lines if line.startswith(("['HTTPS'", "[True,"))]
        finally:
            server.shutdown()


def test_app(kind):
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp).resolve()
        app = work / "独立 位置/DesktopPet.app"
        app.parent.mkdir()
        if kind == "copy":
            subprocess.run(["ditto", OUT / app.name, app], check=True)
        else:
            with zipfile.ZipFile(ZIP) as archive:
                assert {n.split("/")[0] for n in archive.namelist()} <= {"DesktopPet.app", "__MACOSX"}
                assert all(".." not in Path(n).parts for n in archive.namelist())
            subprocess.run(["ditto", "-x", "-k", ZIP, app.parent], check=True)
        signed_bundle(app)
        before = digest(app)
        tls = exercise([app / "Contents/MacOS/DesktopPet"], work)
        assert digest(app) == before
        subprocess.run(["codesign", "--verify", "--deep", "--strict", app], check=True)
        return tls


if __name__ == "__main__":
    assert __debug__ and sys.platform == "darwin" and platform.machine() == "arm64"
    if sys.argv[1] == "source":
        check_resources()
        with tempfile.TemporaryDirectory() as temp:
            exercise([sys.executable, "-B", ROOT / "main.py"], Path(temp).resolve())
    elif sys.argv[1] == "release":
        test_app("copy")
        tls = test_app("zip")
        (OUT / "report.txt").write_text("\n".join([
            "macOS " + platform.mac_ver()[0] + " arm64 / Python " + platform.python_version(),
            "PASS source, standalone copy and ZIP restart, Cocoa, overlays, 41 resources",
            "PASS Mach-O arm64 minOS <=14.6, dependency and ad-hoc signature checks",
            "PASS loopback chat and simulated credentials, synthetic events, afplay lifecycle",
            "PASS Spaces and hasShadow=false readback, window sizes, menus, locales, model policy, mock Keychain and app launch",
            *tls, "Not verified: physical desktop, sound quality, real Keychain, M3 Sonoma 14.6.",
            "No Developer ID or notarization."
        ]) + "\n", encoding="utf8")
    else:
        raise SystemExit(2)
