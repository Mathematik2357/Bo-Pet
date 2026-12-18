"""Create a local, flat allowlisted checkout without Git metadata or user data."""
from pathlib import Path
import hashlib
import re
import sys

from macos_build import ROOT, assets

MODULES = """quick_launch i18n ai_providers ai_client ai_security ai_settings asset_catalog bubble character_sprite chat_history
chat_session chat_window config cpu_monitor diagnostics dialogues macos_keychain macos_ui
main pomodoro resource_paths sound_effects""".split()
FILES = [*(name + ".py" for name in MODULES), *assets(), "requirements-macos.txt",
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
