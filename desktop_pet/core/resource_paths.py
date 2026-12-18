import os
import sys
from pathlib import Path


def app_bundle():
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        binary = Path(sys.executable).resolve().parent
        if (binary.name == "MacOS" and binary.parent.name == "Contents"
                and binary.parent.parent.suffix == ".app"):
            return binary.parent.parent
    return None


def user_data_dir():
    override = os.environ.get("DESKTOPPET_DATA_DIR")
    bundle = app_bundle()
    if override:
        path = Path(override).expanduser().resolve()
        if bundle is None or not path.is_relative_to(bundle):
            return path
        raise ValueError("DESKTOPPET_DATA_DIR 不能位于应用包中")
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/DesktopPet"
    return Path(os.environ.get("APPDATA") or Path.home() / "AppData/Roaming") / "DesktopPet"


DEFAULT_CHARACTER = "hatsune"
DEFAULT_SKIN = "default"


def is_asset_key(value):
    return (
        isinstance(value, str) and bool(value.strip()) and value.isprintable()
        and not value.startswith(".") and value.casefold() != "_asset_candidates"
        and not any(ch in value for ch in "/\\:")
    )


def is_regular_asset(path):
    return not path.is_symlink() and path.is_file()


def get_resource_path(*parts):
    """Locate bundled resources relative to this module, never to the working directory."""
    bundle = app_bundle()
    if bundle:
        resources = bundle / "Contents/Resources"
        if (resources / "assets").is_dir():
            return resources.joinpath(*parts)
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return base.joinpath(*parts)


def asset_roots(builtin=None, external=None):
    """Return external and bundled assets in lookup order, with aliases removed."""
    locations = []
    if sys.platform == "darwin" and builtin is None and external is None:
        locations.append(user_data_dir() / "assets")
    if builtin is None:
        builtin = get_resource_path("assets")
    if external is None:
        program = Path(sys.executable) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[2] / "main.py"
        external = (app_bundle() or program.resolve()).parent / "assets"

    roots = []
    for location in (*locations, external, builtin):
        try:
            path = Path(location)
            if path.is_symlink() or path.is_junction():
                continue
            root = path.resolve()
            if any(part.casefold() == "_asset_candidates" for part in root.parts):
                continue
            if any(root == other or (root.is_dir() and other.is_dir() and root.samefile(other))
                   for other in roots):
                continue
            roots.append(root)
        except (OSError, RuntimeError):
            continue
    return tuple(roots)


def get_character_path(character, *parts):
    return get_resource_path("assets", character, *parts)


def get_skin_path(character, skin, *parts):
    return get_character_path(character, "skins", skin, *parts)
