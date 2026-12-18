"""Run with python -B tests/windows_regression.py from this checkout."""
import os
import sys
import json
import socket
from contextlib import contextmanager
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]


class Loopback(BaseHTTPRequestHandler):
    # diagnostics.chat sends three successes, five cancellations, eight
    # error cases, then context/history and shutdown requests.
    count = 0
    sizes = []
    prompts = []

    def log_message(self, *args):
        pass

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).count += 1
        n = self.count
        self.sizes.append(len(data["messages"]))
        self.prompts.append(data["messages"][0]["content"])
        time.sleep(16 if n == 16 else 0.22)
        status = {9: 401, 10: 403, 11: 402, 12: 429, 13: 503}.get(n, 200)
        body = {14: b"{", 15: b"{}"}.get(n, b'{"choices":[{"message":{"content":"OK"}}]}')
        try:
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass


class Disconnect(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        # A partial reply prevents transparent retries and makes the transport
        # failure independent of the host's treatment of unlistened TCP ports.
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(200)
        self.send_header("Content-Length", "128")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(b"{")
        self.wfile.flush()
        self.server.truncated.set()
        self.connection.shutdown(socket.SHUT_WR)


@contextmanager
def disconnect_server():
    with ThreadingHTTPServer(("127.0.0.1", 0), Disconnect) as server:
        server.truncated = threading.Event()
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield server
            assert server.truncated.is_set(), "Disconnect fixture was not reached"
        finally:
            server.shutdown()


def check(executable=None):
    if sys.platform != "win32" or not __debug__:
        raise SystemExit("Requires Windows Python with assertions enabled")
    with TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Loopback) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        profile = Path(tmp) / ("DesktopPet-check-" + uuid4().hex)
        env = dict(os.environ, DESKTOPPET_DATA_DIR=str(profile), APPDATA=tmp, TEMP=tmp, TMP=tmp, TMPDIR=tmp,
                   DESKTOPPET_CHECK_PORT=str(server.server_port))
        env.pop("DEEPSEEK_API_KEY", None)
        with disconnect_server() as broken:
            env["DESKTOPPET_DISCONNECT_PORT"] = str(broken.server_port)
            try:
                phases = ["clean", "restart"]
                if executable:
                    import shutil
                    phases += ["extension", "restore"]
                for phase in phases:
                    if phase == "extension":
                        # Never place test assets beside the original release.
                        exe = Path(tmp) / "external" / "DesktopPet.exe"
                        exe.parent.mkdir()
                        shutil.copyfile(executable, exe)
                        root = exe.parent / "assets"
                        skin = root / "hatsune/skins/default"
                        (skin/"actions").mkdir(parents=True)
                        source = ROOT/"assets/hatsune/skins/default"
                        for file in ("character.png","actions/walk.png"):
                            shutil.copyfile(source/file,skin/file)
                        (skin/"actions/hover.png").write_bytes(b"invalid")
                        extra = root/"fixture/skins/default"
                        extra.mkdir(parents=True)
                        shutil.copyfile(source/"character.png",extra/"character.png")
                        broken_skin = root/"hatsune/skins/pajamas"
                        broken_skin.mkdir()
                        (broken_skin/"character.png").write_bytes(b"invalid")
                    command = ([str(exe if phase=="extension" else executable), "--self-check", phase] if executable else
                               [sys.executable, "-B", str(Path(__file__).resolve()), "child", phase])
                    cwd = Path(tmp) / "空白 工作目录"
                    cwd.mkdir(exist_ok=True)
                    result = subprocess.run(command, cwd=cwd, env=env, timeout=120)
                    lines = (profile / "checks.txt").read_text("utf8").splitlines()
                    print(lines[-3:] if result.returncode == 0 else lines)
                    if executable:
                        assert any("localized menus" in line for line in lines)
                        hosts = [line for line in lines if "HTTPS" in line]
                        print(hosts)
                        assert len(hosts) == 2 and all("NoError" in h and "True" in h for h in hosts)
                    assert result.returncode == 0 and lines[-2:] == [phase + " OK", "shutdown OK"]
                assert 22 in Loopback.sizes, Loopback.sizes
            finally:
                server.shutdown()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        check()
    else:
        sys.path.insert(0, str(ROOT))
        from desktop_pet import diagnostics
        from desktop_pet import app as main
        from PyQt6.QtNetwork import QSslSocket
        # No public network. Use the existing release assertions against
        # local HTTP and the real Windows Qt event loop and DPAPI.
        def local_tls(host):
            assert QSslSocket.supportsSsl()
            diagnostics.record(QSslSocket.activeBackend())

        diagnostics.tls = local_tls
        sys.argv[1] = "--self-check"
        raise SystemExit(main.main())
