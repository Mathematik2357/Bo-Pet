"""Offline checks. Never launch applications, folders or browsers."""
import os
from pathlib import Path
import plistlib
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def rejected(callback, *args):
    try:
        callback(*args)
    except Exception:
        return
    raise AssertionError("invalid target accepted")


def check(tmp):
    os.environ["DESKTOPPET_DATA_DIR"] = str(tmp)
    os.environ.pop("DEEPSEEK_API_KEY", None)
    from desktop_pet.app import QApplication, DesktopPet, AIClient, ChatSession, ChatWindow, SettingsDialog, PetMenus
    from desktop_pet.core.config import load_config
    from desktop_pet.services.quick_launch import QuickLaunch, entry, launch, web_url
    from PyQt6.QtWidgets import QInputDialog
    from desktop_pet.core.i18n import language
    app = QApplication([])
    pet = DesktopPet(load_config())
    client = AIClient(app, mock=True)
    pet.chat = ChatSession(pet,client)
    chat = ChatWindow(pet.chat)
    settings = SettingsDialog(pet,client)
    menus = PetMenus(app,pet,settings,chat)
    menus.build(application=True)
    q = settings.quick
    opener = q.opener = Mock(return_value=True)
    surfaces = [menu.actions()[2].menu() for menu,_,_ in menus.entries]
    assert len(surfaces)==3 and all(len(m.actions())==1 for m in surfaces)
    surfaces[0].actions()[0].trigger()
    assert settings.tabs.currentWidget() is settings.quick_tab
    folder = tmp / "文件 夹 Ω"
    folder.mkdir()
    q.insert(entry("folder", str(folder), "设置"))
    q.insert(entry("web","http://127.0.0.1:8080/","Local"))
    q.edit(1)
    with patch.object(QInputDialog, "getText", return_value=("Local & 测试",True)):
        q.edit(0)
    q.edit(2)
    language.use("en_US")
    for m in surfaces:
        assert [a.text() for a in m.actions()] == ["设置", "Local && 测试", "", "Manage Quick Launch…"]
        m.actions()[0].trigger()
        m.actions()[1].trigger()
    assert opener.call_count==6 and QuickLaunch().items==q.items
    q.edit(3)
    assert len(QuickLaunch().items)==1 and folder.exists()
    folder.rmdir()
    rejected(launch,q.items[0],opener)
    for bad in ("javascript:alert(0)", "data:text/html,hi", "foo://hi", "file:///tmp",
                "http://evil.test:65536", "https://example.com:0", "https://user@example.org",
                "http://", "https://bad host", "https://foo\\bar", "http://0.0.0.0", "https://x.test/%0a"):
        rejected(web_url,bad)
    for good in ("https://example.org/path", "http://localhost:8080", "http://[::1]:1234", "https://中文.example/好"):
        assert web_url(good).isValid()
    for bad in ("cmd.exe", "bad.bat","xx.ps1","a.sh","x.lnk","x.exe"):
        path = tmp / bad
        path.write_bytes(b"not an application")
        rejected(entry,"app",str(path),"test")
    if sys.platform=="win32":
        from desktop_pet.platforms.windows import launch_windows
        gui = tmp / "示例 GUI.exe"
        data = bytearray(158)
        data[:2]=b"MZ"
        data[60]=64
        data[64:68]=b"PE\0\0"
        data[88:90]=b"\x0b\x02"
        data[156]=2
        gui.write_bytes(data)
        shortcut = tmp / "ok.lnk"
        shortcut.write_bytes(b"mock")
        with patch.object(launch_windows,"read_link",return_value=(str(gui),"",str(tmp))) as reader:
            item=entry("app",str(shortcut),"test")
            launch(item,opener)
            assert opener.call_args.args == ("app",gui)
            for target,args,work in [(str(gui),"/run",""),(str(gui),"",str(tmp.parent)),
                                     (r"\\host\bad.exe","",""),(str(tmp/"cmd.exe"),"","")]:
                reader.return_value=(target,args,work)
                rejected(launch,item,opener)
            assert reader.call_count==6
        rejected(entry,"store","custom!command","unsafe")
    with patch.object(sys,"platform","darwin"):
        bundle=tmp / "示例 App.app"
        contents=bundle/"Contents"
        binary=contents/"MacOS"/"test"
        binary.parent.mkdir(parents=True)
        binary.write_bytes(bytes.fromhex("cffaedfe"))
        binary.chmod(0o755)
        (contents/"Info.plist").write_bytes(plistlib.dumps(dict(CFBundlePackageType="APPL",CFBundleExecutable="test")))
        rejected(entry,"folder",str(bundle),"bad")
        item=entry("app",str(bundle),"App")
        launch(item,opener)
        assert opener.call_args.args == ("app",bundle)
        binary.unlink()
        rejected(launch,item,opener)
    menus.close()
    client.shutdown()
    pet._sound_effects.shutdown()
    print("PASS Quick Launch CRUD, reload, menu sync, Unicode, invalid inputs, mocked platform launches")


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        check(Path(temp).resolve())
