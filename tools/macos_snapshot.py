"""Create a local allowlisted checkout without Git metadata or user data."""
from pathlib import Path
import hashlib
import re
import sys

from macos_build import ROOT, assets

MODULES = [
    "desktop_pet.ai.ai_client",
    "desktop_pet.ai.ai_providers",
    "desktop_pet.ai.ai_security",
    "desktop_pet.ai.chat_history",
    "desktop_pet.ai.chat_session",
    "desktop_pet.app",
    "desktop_pet.core.asset_catalog",
    "desktop_pet.core.config",
    "desktop_pet.core.dialogues",
    "desktop_pet.core.i18n",
    "desktop_pet.core.resource_paths",
    "desktop_pet.diagnostics",
    "desktop_pet.pet.character_sprite",
    "desktop_pet.platforms.macos.macos_keychain",
    "desktop_pet.platforms.macos.macos_ui",
    "desktop_pet.services.cpu_monitor",
    "desktop_pet.services.pomodoro",
    "desktop_pet.services.quick_launch",
    "desktop_pet.services.sound_effects",
    "desktop_pet.ui.ai_settings",
    "desktop_pet.ui.bubble",
    "desktop_pet.ui.chat_window",
]
FILES = ["main.py", "VERSION", "tools/release_version.py",
         "desktop_pet/__init__.py",
         "desktop_pet/ai/__init__.py",
         "desktop_pet/core/__init__.py",
         "desktop_pet/pet/__init__.py",
         "desktop_pet/platforms/__init__.py",
         "desktop_pet/platforms/macos/__init__.py",
         "desktop_pet/services/__init__.py",
         "desktop_pet/ui/__init__.py",
         "requirements/runtime.txt", "requirements/dev.txt", "requirements/macos.lock.txt",
         *(name.replace(".", "/") + ".py" for name in MODULES), *assets(), "requirements-macos.txt",
         "build_macos.sh", "tools/macos_build.py", "tests/macos_release.py",
         "tests/test_render.py", "tests/test_quick_launch.py", "tests/test_platforms.py", "tests/test_locales.py", "tests/test_providers.py", "tests/windows_regression.py", ".github/workflows/build-macos.yml",
         "docs/MAC_BUILD.md"]


def snapshot(dest):
    dest = dest.resolve()
    if dest.exists() or dest == ROOT or (dest / ".git").exists():
        raise SystemExit("Use a new empty destination")
    contents = {}
    for name in FILES:
        if Path(name).name in {"quick_launch.json", "config.json"} or set(Path(name).parts) & {
                "_asset_candidates", ".git", "history", "original", "asset_history"}:
            raise SystemExit("Unapproved snapshot input")
        src = ROOT / name
        if not src.is_file() or src.resolve() != src or any(
                (ROOT / p).is_symlink() or (ROOT / p).is_junction() for p in src.relative_to(ROOT).parents):
            raise SystemExit(f"Missing or indirect input: {name}")
        data = src.read_bytes()
        if src.suffix in {".py", ".txt", ".json", ".sh", ".yml", ".md"}:
            data = data.replace(b"\r\n", b"\n")
            if re.search(rb'(?i)(?:sk-[a-z0-9_-]{20,}|gh[pousr]_[a-z0-9]{20,}|github_pat_|'
                         rb'-----BEGIN [A-Z ]*PRIVATE KEY|Bearer [a-z0-9._-]{16,}|'
                         rb'"api_key_encrypted"\s*:\s*"[^"]+|[a-z]:\\users\\)', data):
                raise SystemExit(f"Review possible sensitive value in {name}")
        contents[name] = data
    dest.mkdir(parents=True)
    digest = hashlib.sha256()
    for name, data in sorted(contents.items()):
        path = dest / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        digest.update(name.encode() + b"\0" + hashlib.sha256(data).digest())
    print(f"{len(contents)} files, {sum(map(len, contents.values()))} bytes, manifest {digest.hexdigest()}")


if __name__ == "__main__":
    snapshot(Path(sys.argv[1]))
