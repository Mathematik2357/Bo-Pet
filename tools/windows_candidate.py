"""Preflight and verify candidate output. No reads from the user's app profile."""
import hashlib
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zipfile

from macos_build import assets, ROOT
from macos_snapshot import FILES, MODULES, snapshot

VERSION = "v1.1.1"


def preflight(names):
    planned = set(assets())
    assert len(planned) == len(names) == 41 and planned == set(names)
    assert planned == {f for f in FILES if f.startswith("assets/")}
    assert {"desktop_pet.core.i18n", "desktop_pet.ai.ai_providers", "desktop_pet.services.quick_launch", "desktop_pet.platforms.macos.macos_ui", "desktop_pet.platforms.macos.macos_keychain"} <= set(MODULES)
    assert (ROOT / "desktop_pet/platforms/windows/launch_windows.py").is_file()
    assert {p.relative_to(ROOT).as_posix() for p in (ROOT/"assets").rglob("*")
            if p.is_file() and "original" not in p.parts} == planned
    assert len(FILES)==len(set(FILES))
    for file in ("build_macos.sh", "tests/macos_release.py", ".github/workflows/build-macos.yml"):
        assert f"DesktopPet-{VERSION}-macOS-arm64.zip" in (ROOT/file).read_text("utf8")
    with TemporaryDirectory() as tmp:
        snapshot(Path(tmp)/"check")
    print("PASS candidate manifest")


def verify(path):
    from PyInstaller.archive.readers import CArchiveReader
    from pefile import PE
    pe = PE(str(path), fast_load=True)
    assert pe.FILE_HEADER.Machine == 0x8664 and pe.OPTIONAL_HEADER.Subsystem == 2
    pe.parse_data_directories(directories=[2])
    assert {3,14,16} <= {entry.id for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries}
    strings = next(info.StringTable[0].entries for group in pe.FileInfo for info in group
                   if info.Key == b"StringFileInfo")
    assert strings[b"ProductVersion"].decode() == VERSION[1:] and strings[b"ProductName"] == b"DesktopPet"
    assert strings[b"FileVersion"].decode() == VERSION[1:]
    fixed = pe.VS_FIXEDFILEINFO[0]
    major, minor, patch = map(int, VERSION[1:].split("."))
    assert fixed.FileVersionMS == fixed.ProductVersionMS == (major << 16 | minor)
    assert fixed.FileVersionLS == fixed.ProductVersionLS == patch << 16
    assert not fixed.FileFlags & 0x2
    pe.close()
    pkg = CArchiveReader(str(path))
    names = {n.replace("\\","/"):n for n in pkg.toc}
    assert set(assets()) == {n for n in names if n.startswith("assets/")}
    for n in assets():
        assert pkg.extract(names[n]) == (ROOT/n).read_bytes()
    modules = pkg.open_embedded_archive("PYZ.pyz").toc
    assert not {"workspace","agent_backend"}.intersection(modules)
    assert {"desktop_pet.core.i18n","desktop_pet.ai.ai_providers","desktop_pet.services.quick_launch","desktop_pet.platforms.windows.launch_windows","desktop_pet.platforms.windows.windows_fullscreen"} <= set(modules)
    for n in names:
        assert not set(Path(n).parts) & {"history", ".git", "_asset_candidates", "asset_history", "original"}
        assert Path(n).name not in ("config.json", "quick_launch.json", "work_sessions.json", "checks.txt")
        assert not n.endswith((".sqlite3", ".log", ".key", ".env"))
    assert any(n.endswith("qschannelbackend.dll") for n in names)
    print("PASS x64 GUI, Qt TLS, modules and 41 byte-identical embedded resources")


def release(path):
    sys.path.insert(0, str(ROOT/"tests"))
    from windows_regression import check
    verify(path)
    zip_path = path.with_name(f"DesktopPet-{VERSION}-Windows-x64.zip")
    with zipfile.ZipFile(zip_path, "x", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(path,"DesktopPet.exe")
    with TemporaryDirectory() as temp, zipfile.ZipFile(zip_path) as z:
        assert z.namelist() == ["DesktopPet.exe"] and z.testzip() is None
        copy = Path(z.extract("DesktopPet.exe",temp))
        assert copy.read_bytes() == path.read_bytes()
        check(copy)
    for file in (path,zip_path):
        digest = hashlib.sha256(file.read_bytes()).hexdigest()
        file.with_suffix(file.suffix+".sha256").write_text(f"{digest}  {file.name}\n","ascii")
        print(file, digest)


if __name__=="__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    if sys.argv[1]=="--preflight":
        preflight(sys.argv[2:])
    else:
        release(Path(sys.argv[1]).resolve())
