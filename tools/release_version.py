"""Shared release version and build metadata."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PLATFORMS = ("Windows-x64", "macOS-arm64")


def parse_version(value):
    if not re.fullmatch(r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){2}", value):
        raise ValueError("VERSION must be MAJOR.MINOR.PATCH")
    numbers = tuple(map(int, value.split(".")))
    if any(number > 65535 for number in numbers):
        raise ValueError("Version components must fit Windows 16-bit fields")
    return numbers


def version():
    value = (ROOT / "VERSION").read_text("ascii").strip()
    parse_version(value)
    return value


def mac_build_number(value):
    major, minor, patch = parse_version(value)
    # Keep bundle versions ahead of the deployed legacy build 11101.
    return f"{11100 + major}.{minor}.{patch}"


def zip_name(value, platform):
    return f"DesktopPet-v{value}-{platform}.zip"


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def manifest(platform, directory):
    value = version()
    package = directory / zip_name(value, platform)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise SystemExit("Build provenance requires a clean Git checkout")
    record = {"version": value, "platform": platform, "commit": commit,
              "file": package.name, "sha256": sha256(package)}
    (directory / "build.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("version")
    name = commands.add_parser("zip-name")
    name.add_argument("platform", choices=PLATFORMS)
    windows = commands.add_parser("windows-resource")
    windows.add_argument("output", type=Path)
    metadata = commands.add_parser("manifest")
    metadata.add_argument("platform", choices=PLATFORMS)
    metadata.add_argument("directory", type=Path)
    args = parser.parse_args()
    if args.command == "version":
        print(version())
    elif args.command == "zip-name":
        print(zip_name(version(), args.platform))
    elif args.command == "windows-resource":
        value = version()
        numeric = ",".join(map(str, (*parse_version(value), 0)))
        template = (ROOT / "tools/windows-version.txt").read_text("ascii")
        args.output.write_text(template.replace("@NUMERIC@", numeric).replace("@VERSION@", value),
                               encoding="ascii")
    else:
        manifest(args.platform, args.directory)


if __name__ == "__main__":
    main()
