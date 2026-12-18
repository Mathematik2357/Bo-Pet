"""Local, opt-in shortcuts. No import from pet resources or chat."""
import html
import ipaddress
import json
import os
from pathlib import Path
import plistlib
import re
import sys

from PyQt6.QtCore import QProcess, QSaveFile, QIODevice, QUrl, Qt, pyqtSignal
from PyQt6.QtGui import QAction, QDesktopServices
from PyQt6.QtWidgets import (QFileDialog, QGridLayout, QInputDialog, QLabel, QListWidget,
                             QMessageBox, QPushButton, QVBoxLayout, QWidget)
from desktop_pet.core.config import CONFIG_PATH
from desktop_pet.core.i18n import language, tr

KINDS = ("app", "folder", "web", "store")
COMMON = ("Codex", "DeepSeek Harness", "Visual Studio Code")
FAIL = "无法打开，请检查目标是否存在、权限及安全限制。"


def require(condition):
    if not condition:
        raise ValueError


def web_url(text):
    require(not re.search(r"[\s\\]|%(?![0-9a-fA-F]{2})|%0[ad]", text, re.I))
    url = QUrl(text, QUrl.ParsingMode.StrictMode)
    require(url.isValid() and url.scheme() in ("http", "https") and url.host())
    authority = text.split("://", 1)[1].split("/", 1)[0]
    require(not url.userInfo() and "@" not in authority and "%" not in authority.split("?")[0])
    require(0 < url.port(443) <= 65535 and not authority.endswith(":"))
    host = url.host().lower()
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        require(host == "localhost" or ("." in host and not host.split(".")[-1].isdigit()
                and all(re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                        for label in host.encode("idna").decode().split("."))))
    else:
        require(addr.is_loopback or (addr.is_global and not addr.is_multicast))
    return url


def local(raw):
    path = Path(raw)
    require(path.is_absolute() and not raw.startswith(("\\", "//")) and ".." not in path.parts)
    if sys.platform == "win32":
        import ctypes
        require(re.fullmatch("[a-zA-Z]:", path.drive) and ":" not in raw[2:])
        require(not any(part.lower() == "windowsapps" or part.endswith((" ", ".")) for part in path.parts))
        require(ctypes.windll.kernel32.GetDriveTypeW(path.anchor) in (2, 3, 6))
        for parent in reversed((path, *path.parents)):
            require(not parent.is_symlink() and not parent.is_junction())
    require(path.resolve(strict=True) == path)
    return path


def windows_gui(path):
    require(path.suffix.lower() == ".exe" and path.is_file())
    require(not re.fullmatch(
        r"(?:cmd|powershell(?:_ise)?|pwsh|wscript|cscript|mshta|rundll32|regsvr32|msiexec|"
        r"explorer|wt|windowsterminal|conhost|wsl|bash|sh|mintty|git-bash|node|javaw?|"
        r"pythonw?[\d.]*|pyw?|rubyw?|perl|autohotkey.*|msbuild|hh|control|mmc|regedit)", path.stem, re.I))
    with path.open("rb") as f:
        header = f.read(64)
        require(len(header) == 64 and header[:2] == b"MZ")
        f.seek(int.from_bytes(header[60:], "little"))
        pe = f.read(94)
        require(len(pe) == 94 and pe[:4] == b"PE\0\0" and pe[24:26] in (b"\x0b\x01", b"\x0b\x02"))
        require(pe[92:94] == b"\x02\x00" and not pe[23] & 0x20)  # GUI subsystem, not DLL
    return path


def mac_app(path):
    require(path.is_dir() and path.suffix.lower() == ".app")
    contents = path / "Contents"
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    require(isinstance(info, dict) and info.get("CFBundlePackageType") == "APPL")
    binary = info.get("CFBundleExecutable")
    require(isinstance(binary, str) and binary and Path(binary).name == binary)
    exe = contents / "MacOS" / binary
    require(exe.is_file() and exe.resolve().is_relative_to(path) and os.access(exe, os.X_OK))
    require(info.get("CFBundleIdentifier") not in ("com.apple.Terminal", "com.apple.ScriptEditor2"))
    with exe.open("rb") as f:
        require(f.read(4).hex() in ("cffaedfe", "cefaedfe", "cafebabe", "cafebabf"))
    return path


def resolve(kind, raw):
    require(isinstance(raw, str) and raw and raw.isprintable() and len(raw) <= 8192)
    if kind == "web":
        return web_url(raw)
    if kind == "store":
        require(sys.platform == "win32")
        from desktop_pet.platforms.windows import launch_windows as win
        require(raw == win.CODEX and win.installed())
        return raw
    path = local(raw)
    if kind == "folder":
        require(path.is_dir() and path.suffix.lower() != ".app")
        return path
    require(kind == "app")
    if sys.platform == "darwin":
        return mac_app(path)
    require(sys.platform == "win32")
    if path.suffix.lower() == ".lnk":
        from desktop_pet.platforms.windows import launch_windows as win
        require(path.is_file() and path.stat().st_size < 1024 * 1024)
        target, args, work = win.read_link(path)
        require(not args)
        path = local(target)
        require(not work or local(work) == path.parent)
    return windows_gui(path)


def entry(kind, raw, name):
    require(kind in KINDS and isinstance(name, str) and name.strip() and name.isprintable() and len(name)<=100)
    target = resolve(kind, raw)
    return dict(kind=kind, path=raw, name=name.strip(),
                target=target.toString() if kind == "web" else str(target))


def dispatch(kind, target):
    if kind == "store":
        from desktop_pet.platforms.windows import launch_windows as win
        return win.activate_codex()
    if kind == "app" and sys.platform == "win32":
        ok, _ = QProcess.startDetached(str(target), [], str(target.parent))
        return ok
    return QDesktopServices.openUrl(target if kind == "web" else QUrl.fromLocalFile(str(target)))


def launch(item, opener=dispatch):
    checked = entry(item["kind"], item["path"], item["name"])
    require(item == checked)
    kind = item["kind"]
    target = checked["target"]
    require(opener(kind, web_url(target) if kind == "web" else Path(target) if kind != "store" else target))


def detect(name):
    require(name in COMMON)
    if sys.platform == "darwin":
        for folder in (Path("/Applications"), Path.home() / "Applications"):
            path = folder / (name + ".app")
            if path.exists():
                return entry("app", str(path), name)
    elif sys.platform == "win32":
        from desktop_pet.platforms.windows import launch_windows as win
        if name == "Codex" and win.installed():
            return entry("store", win.CODEX, name)
        for key in ("APPDATA", "ProgramData"):
            if not os.getenv(key):
                continue
            root = Path(os.environ[key]) / "Microsoft/Windows/Start Menu/Programs"
            for folder in (root, root / name):
                link = folder / (name+".lnk")
                if link.is_file():
                    return entry("app", str(link), name)
    return None


class QuickLaunch(QWidget):
    changed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.file = CONFIG_PATH.with_name("quick_launch.json")
        self.items = []
        self.opener = dispatch
        self.menus = []
        layout = QVBoxLayout(self)
        hint = QLabel("仅在本机保存。删除快捷项不会删除应用或文件。网址由默认浏览器打开，请勿保存含密钥的网址。")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        buttons = QGridLayout()
        for i, name in enumerate(COMMON):
            b = QPushButton(name)
            b.clicked.connect(lambda _, n=name: self.common(n))
            buttons.addWidget(b, 0, i)
        for i, label in enumerate(("添加应用…", "添加文件夹…", "添加网址…")):
            b = QPushButton(label)
            b.clicked.connect(lambda _, k=KINDS[i]: self.add(k))
            buttons.addWidget(b, 1, i)
        layout.addLayout(buttons)
        self.rows = QListWidget()
        layout.addWidget(self.rows)
        edits = QGridLayout()
        self.buttons = []
        for i, label in enumerate(("重命名", "上移", "下移", "删除")):
            b = QPushButton(label)
            b.clicked.connect(lambda _, op=i: self.edit(op))
            edits.addWidget(b, 0, i)
            self.buttons.append(b)
        layout.addLayout(edits)
        self.rows.currentRowChanged.connect(self.enable)
        language.changed.connect(self.refresh)
        self.unreadable = False
        try:
            if self.file.exists():
                data = json.loads(self.file.read_text("utf8"))
                require(isinstance(data, list))
                for item in data:
                    require(isinstance(item, dict) and set(item) == {"kind","path","name","target"})
                    require(all(isinstance(v,str) and v.isprintable() and v for v in item.values()))
                    require(item["kind"] in KINDS)
                self.items = data
        except (ValueError, OSError, RecursionError):
            self.unreadable = True
        self.refresh()

    def enable(self, row):
        for i, b in enumerate(self.buttons):
            b.setEnabled(row >= 0 and not (i == 1 and row == 0 or i == 2 and row == len(self.items)-1))

    def attach(self, menu, manage):
        self.menus.append((menu, manage))
        self.populate(menu, manage)

    def populate(self, menu, manage):
        menu.clear()
        for item in self.items:
            action = menu.addAction(item["name"].replace("&","&&"))
            action.triggered.connect(lambda _, item=item: self.open(item))
        if self.items:
            menu.addSeparator()
        menu.addAction(tr("管理快捷启动…"), manage)
        for action in menu.actions():
            action.setMenuRole(QAction.MenuRole.NoRole)

    def refresh(self, index=None):
        row = self.rows.currentRow() if index is None else index
        self.rows.clear()
        for item in self.items:
            self.rows.addItem(item["name"])
            self.rows.item(self.rows.count()-1).setToolTip("<qt>"+html.escape(item["path"])+"</qt>")
        self.rows.setCurrentRow(min(max(row,0), len(self.items)-1))
        self.enable(self.rows.currentRow())
        for menu, manage in self.menus:
            self.populate(menu, manage)

    def commit(self, items, row):
        require(not self.unreadable and not self.file.is_symlink())
        body = json.dumps(items, ensure_ascii=False, indent=2).encode()
        out = QSaveFile(str(self.file))
        require(out.open(QIODevice.OpenModeFlag.WriteOnly))
        require(out.write(body)==len(body) and out.commit())
        self.items = items
        self.refresh(row)
        self.changed.emit()

    def open(self, item):
        try:
            launch(item, self.opener)
        except Exception:
            QMessageBox.warning(self, tr("快捷启动"), tr(FAIL))

    def common(self, name):
        try:
            found = detect(name)
        except Exception:
            found = None
        if found:
            self.insert(found)
        elif name == "DeepSeek Harness":
            answer = QMessageBox.question(self, name, tr("未找到可靠的桌面入口。要添加已运行的 Harness 本地网址吗？选择否可手动选择应用。"),
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No |
                                    QMessageBox.StandardButton.Cancel)
            if answer == QMessageBox.StandardButton.Cancel:
                return
            if answer == QMessageBox.StandardButton.Yes:
                self.add("web", name)
            else:
                self.add("app", name)
        else:
            self.add("app", name)

    def add(self, kind, name=""):
        try:
            if kind == "web":
                raw, ok = QInputDialog.getText(self, tr("添加网址…"), tr("网址（HTTP 或 HTTPS）"))
                if not ok:
                    return
                if name:
                    require(web_url(raw).host() in ("localhost", "127.0.0.1", "::1"))
                name = name or web_url(raw).host()
            elif kind == "folder":
                raw = QFileDialog.getExistingDirectory(self, tr("添加文件夹…"))
            else:
                pattern = "Apps (*.app)" if sys.platform == "darwin" else "Apps (*.exe *.lnk)"
                pattern = pattern.replace("Apps", tr("应用"))
                raw, _ = QFileDialog.getOpenFileName(self, tr("添加应用…"), "", pattern,
                                                     options=QFileDialog.Option.DontResolveSymlinks)
            if raw:
                self.insert(entry(kind, raw, name or Path(raw).stem))
        except Exception:
            QMessageBox.warning(self, tr("快捷启动"), tr(FAIL))

    def insert(self, item):
        try:
            self.commit([*self.items, item], len(self.items))
        except Exception:
            QMessageBox.warning(self, tr("快捷启动"), tr("无法保存快捷项，请检查配置文件及权限。"))

    def edit(self, op):
        row = self.rows.currentRow()
        items = list(self.items)
        if row < 0:
            return
        try:
            if op == 0:
                name, ok = QInputDialog.getText(self, tr("重命名"), tr("名称"), text=items[row]["name"])
                if not ok:
                    return
                require(name.strip() and name.isprintable() and len(name)<=100)
                items[row] = dict(items[row], name=name.strip())
            elif op in (1,2):
                other = row + (-1 if op==1 else 1)
                require(0<=other<len(items))
                items[row], items[other] = items[other], items[row]
                row = other
            else:
                items.pop(row)
            self.commit(items,row)
        except Exception:
            QMessageBox.warning(self, tr("快捷启动"), tr("无法保存快捷项，请检查配置文件及权限。"))
