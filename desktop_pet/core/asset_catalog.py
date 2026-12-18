"""Discover installed characters and resolve an outfit as one indivisible directory."""
import json
import logging
from dataclasses import dataclass
from pathlib import Path

from desktop_pet.pet.character_sprite import SkinSprite
from desktop_pet.core.resource_paths import DEFAULT_CHARACTER, DEFAULT_SKIN, asset_roots, is_asset_key, is_regular_asset


logger = logging.getLogger(__name__)


def _folders(directory):
    if directory.is_symlink() or directory.is_junction():
        return ()
    try:
        return sorted(
            (entry for entry in directory.iterdir()
             if is_asset_key(entry.name) and not entry.is_symlink()
             and not entry.is_junction() and entry.is_dir()),
            key=lambda entry: entry.name.casefold(),
        )
    except (FileNotFoundError, NotADirectoryError):
        return ()
    except OSError as error:
        logger.warning("无法扫描素材目录 %s：%s", directory, error)
        return ()


def _display_name(directory):
    path = directory / "meta.json"
    if is_regular_asset(path):
        try:
            document = json.loads(path.read_text(encoding="utf-8-sig"))
            name = document.get("name") if isinstance(document, dict) else None
            if isinstance(name, str) and name.strip() and name.strip().isprintable():
                return name.strip()
        except (OSError, ValueError, RecursionError):
            pass
    return directory.name


@dataclass(frozen=True)
class Skin:
    name: str
    directory: Path


@dataclass(frozen=True)
class Character:
    name: str
    directories: tuple[Path, ...]
    skins: dict[str, Skin]


class AssetCatalog:
    def __init__(self, builtin=None, external=None):
        self.roots = asset_roots(builtin, external)
        self._checks = {}
        self.refresh()

    def _valid_main(self, path):
        if not is_regular_asset(path):
            return False
        try:
            info = path.stat()
            stamp = (info.st_mtime_ns, info.st_size, info.st_ino)
        except OSError:
            return False
        cached = self._checks.get(path)
        if cached and cached[0] == stamp:
            return cached[1]
        try:
            SkinSprite(path)
            valid = True
        except (ValueError, OSError) as error:
            logger.warning("无法使用皮肤主图 %s：%s", path, error)
            valid = False
        self._checks[path] = (stamp, valid)
        return valid

    def refresh(self):
        # Keep role-only overrides even when their directory has no skins.
        sources = {}
        for root in self.roots:
            for directory in _folders(root):
                sources.setdefault(directory.name, []).append(directory)
        self._sources = {role: tuple(paths) for role, paths in sources.items()}
        self.characters = {}
        for role, directories in self._sources.items():
            skins = {}
            for directory in directories:
                for skin in _folders(directory / "skins"):
                    if skin.name not in skins and self._valid_main(skin / "character.png"):
                        skins[skin.name] = Skin(_display_name(skin), skin)
            if skins:
                self.characters[role] = Character(_display_name(directories[0]), directories, skins)

    def role_directories(self, role):
        # The last-resort GIF or placeholder may still have valid role resources.
        return self._sources.get(role, ())

    def load_sprite(self, role, skin):
        """Always decode a fresh main image before activating a selection."""
        if not is_asset_key(role) or not is_asset_key(skin):
            return None
        character = self.characters.get(role)
        if character is None or skin not in character.skins:
            return None
        selected = character.skins[skin]
        path = selected.directory / "character.png"
        try:
            return SkinSprite(path)
        except (OSError, ValueError) as error:
            logger.warning("皮肤主图加载失败 %s：%s", path, error)
            # A file may have been replaced between enumeration and activation.
            self._checks.pop(path, None)
            self.refresh()
            updated = self.characters.get(role)
            alternate = updated.skins.get(skin) if updated else None
            if alternate and alternate.directory != selected.directory:
                try:
                    return SkinSprite(alternate.directory / "character.png")
                except (OSError, ValueError):
                    pass
            return None

    def startup_selection(self, character, skin):
        options = (
            (character, skin),
            (character, DEFAULT_SKIN),
            (DEFAULT_CHARACTER, DEFAULT_SKIN),
        )
        for role, outfit in dict.fromkeys(options):
            sprite = self.load_sprite(role, outfit)
            if sprite is not None:
                return role, outfit, sprite
        return DEFAULT_CHARACTER, DEFAULT_SKIN, None
