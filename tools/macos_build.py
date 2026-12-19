"""Mac build gates. Run only via build_macos.sh in a clean native venv."""
import importlib.metadata
import platform
import plistlib
import re
import subprocess
import sys
from pathlib import Path

if __package__:
    from .release_version import ROOT, mac_build_number, version
else:
    from release_version import ROOT, mac_build_number, version


def assets():
    yield "assets/locales/zh_CN.json"
    yield "assets/locales/en_US.json"
    for role in ("hatsune", "hutao"):
        root = f"assets/{role}"
        for name in ("meta.json", "dialogues.json", "dialogues.en_US.json", "tray_icon.png", "sounds/drop.wav"):
            yield f"{root}/{name}"
        for name in (("idle.gif", "click.gif", "sounds/click.wav") if role == "hatsune"
                     else ("sounds/click_1.wav", "sounds/click_2.wav")):
            yield f"{root}/{name}"
        for skin in (("default", "pajamas") if role == "hatsune" else ("default",)):
            base = f"{root}/skins/{skin}"
            yield f"{base}/meta.json"
            yield f"{base}/character.png"
            for action in ("hover", "drag", "sleep", "sweat", "walk", "walk_2"):
                yield f"{base}/actions/{action}.png"


def check_binary(path, *, bundled=True):
    arch = subprocess.check_output(["lipo", "-archs", path], text=True).strip().split()
    if "arm64" not in arch or (bundled and arch != ["arm64"]):
        raise SystemExit(f"Unexpected architecture {arch}: {path}")
    commands = subprocess.check_output(["otool", "-arch", "arm64", "-l", path], text=True)
    versions = re.findall(r"cmd LC_(?:BUILD_VERSION|VERSION_MIN_MACOSX)\s+cmdsize \d+\s+"
                          r"(?:platform (?:1|macos|MACOS)\s+)?(?:minos|version) ([\d.]+)", commands)
    if not versions or any(tuple(map(int, v.split("."))) > (14, 6, 0) for v in versions):
        raise SystemExit(f"Unverified Sonoma compatibility {versions}: {path}")


def verify_versions(path):
    for line in path.read_text().splitlines():
        if "==" in line:
            name, version = line.split("==")
            if importlib.metadata.version(name) != version:
                raise SystemExit(f"Expected {line}")


def prepare(work):
    if sys.version_info[:3] != (3, 14, 7):
        raise SystemExit("Use CPython 3.14.7")
    check_binary(Path(sys.executable).resolve(), bundled=False)
    for filename in ("runtime.txt", "dev.txt", "macos.lock.txt"):
        verify_versions(ROOT / "requirements" / filename)
    for name in assets():
        path = ROOT / name
        if not path.is_file() or path.resolve() != path:
            raise SystemExit(f"Missing or indirect asset: {name}")
    (work / "assets.txt").write_text("\n".join(assets()) + "\n")
    from PIL import Image, ImageOps
    with Image.open(ROOT / "assets/hatsune/skins/default/character.png") as src:
        image = src.convert("RGBA")
    image = image.crop(image.getchannel("A").getbbox())
    margin = round(image.width * .21)
    head = image.crop((margin, 0, image.width - margin, round(image.height * .44)))
    canvas = Image.new("RGBA", (1024, 1024))
    canvas.paste(ImageOps.pad(head, (960, 960), method=Image.Resampling.LANCZOS), (32, 32))
    canvas.save(work / "head.png")


def check_links(path, contents):
    """Reject non-system absolute dependencies and paths escaping the bundle."""
    loads = subprocess.check_output(["otool", "-L", path], text=True).splitlines()[1:]
    commands = subprocess.check_output(["otool", "-l", path], text=True)
    rpaths = re.findall(r"cmd LC_RPATH\s+cmdsize \d+\s+path (.*?) \(offset", commands)
    roots = [contents / "Frameworks", path.parent]
    for value in rpaths:
        for prefix, base in (("@loader_path", path.parent), ("@executable_path", contents / "MacOS")):
            if value == prefix or value.startswith(prefix + "/"):
                roots.append((base / value[len(prefix):].lstrip("/")).resolve())
    for ref in [line.strip().split(" (compatibility")[0] for line in loads] + rpaths:
        if ref.startswith(("/System/Library/", "/usr/lib/")) and ".." not in Path(ref).parts:
            continue
        if ref.startswith("@rpath/") and ".." not in Path(ref).parts:
            if any((root / ref[7:]).exists() for root in roots) or path.as_posix().endswith("/" + ref[7:]):
                continue
        for prefix, base in (("@loader_path", path.parent), ("@executable_path", contents / "MacOS")):
            if ref == prefix or ref.startswith(prefix + "/"):
                target = (base / ref[len(prefix):].lstrip("/")).resolve()
                if target.is_relative_to(contents.resolve()) and target.exists():
                    break
        else:
            raise SystemExit(f"Unresolved dependency in {path.name}: {ref}")


def signed_bundle(bundle):
    import os
    import tempfile
    contents = bundle / "Contents"
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    expected = dict(CFBundleName="DesktopPet", CFBundleDisplayName="DesktopPet",
                    CFBundleIdentifier="io.desktoppet.DesktopPet", CFBundleShortVersionString=version(),
                    CFBundleVersion=mac_build_number(version()), LSMinimumSystemVersion="14.6", LSUIElement=False,
                    CFBundleExecutable="DesktopPet")
    if any(info.get(k) != v for k, v in expected.items()) or not os.access(
            contents / "MacOS/DesktopPet", os.X_OK):
        raise SystemExit("Bad metadata or executable mode")
    icon = contents / "Resources" / info["CFBundleIconFile"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "test.iconset"
        subprocess.run(["iconutil", "-c", "iconset", icon, "-o", folder], check=True)
        for size in (16, 32, 128, 256, 512):
            for suffix in ("", "@2x"):
                if not (folder / f"icon_{size}x{size}{suffix}.png").is_file():
                    raise SystemExit("Incomplete ICNS")
    verify(bundle, signed=True)
    subprocess.run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", bundle], check=True)
    details = subprocess.check_output(["codesign", "-dv", "--verbose=4", bundle],
                                      stderr=subprocess.STDOUT, text=True)
    if "Signature=adhoc" not in details:
        raise SystemExit("Expected ad-hoc signature")
    print("Ad-hoc signature verified. No Developer ID or notarization.")


def verify(bundle, *, signed=False):
    contents = bundle / "Contents"
    resources = contents / "Resources"
    actual = {p.relative_to(resources).as_posix() for p in (resources / "assets").rglob("*") if p.is_file()}
    if actual != set(assets()):
        raise SystemExit(f"Asset mismatch: {actual ^ set(assets())}")
    for name in actual:
        path = resources / name
        if not path.resolve().is_relative_to(contents.resolve()) or path.read_bytes() != (ROOT / name).read_bytes():
            raise SystemExit(f"Unexpected content: {name}")
    binaries = []
    for path in contents.rglob("*"):
        if (set(path.parts) & {"_asset_candidates", "asset_history", "history", ".git", ".venv"}
                or path.name in {"config.json", "quick_launch.json", "checks.txt"} or path.name.startswith(".env")
                or path.suffix.lower() in {".log", ".sqlite3", ".exe", ".pem", ".key", ".p12"}):
            raise SystemExit(f"Unexpected bundle entry: {path.name}")
        if path.is_symlink():
            if not path.resolve(strict=True).is_relative_to(contents.resolve()):
                raise SystemExit(f"External link: {path}")
            continue
        if path.is_file():
            with path.open("rb") as stream:
                if stream.read(4).hex() in ("cffaedfe", "cefaedfe", "cafebabe", "cafebabf", "feedfacf", "feedface"):
                    check_binary(path)
                    if signed:
                        check_links(path, contents)
                        subprocess.run(["codesign", "--verify", "--strict", path], check=True)
                    binaries.append(path.name)
    for required in ("DesktopPet", "libqcocoa.dylib", "libqsecuretransportbackend.dylib"):
        if required not in binaries:
            raise SystemExit(f"Missing {required}")
    if signed:
        print(f"Verified signed ARM64 components: {len(binaries)}, minOS <= 14.6")
        return
    info = contents / "Info.plist"
    data = plistlib.loads(info.read_bytes())
    data.update(CFBundleName="DesktopPet", CFBundleDisplayName="DesktopPet",
                CFBundleIdentifier="io.desktoppet.DesktopPet", CFBundleShortVersionString=version(),
                CFBundleVersion=mac_build_number(version()), LSMinimumSystemVersion="14.6", LSUIElement=False)
    info.write_bytes(plistlib.dumps(data))
    print(f"Verified {len(binaries)} binaries, {len(actual)} assets")


if __name__ == "__main__":
    if sys.platform != "darwin" or platform.machine() != "arm64":
        raise SystemExit("Requires native Apple Silicon")
    {"prepare": prepare, "verify": verify, "signed": signed_bundle}[sys.argv[1]](Path(sys.argv[2]))
