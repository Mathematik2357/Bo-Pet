"""Verify both CI packages and create a draft GitHub Release."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from tools.release_version import PLATFORMS, ROOT, parse_version, sha256, zip_name

WORKFLOW = ".github/workflows/release.yml"
ARTIFACT = {"Windows-x64": "windows-x64", "macOS-arm64": "macos-arm64"}


def gh(*args, capture=False):
    result = subprocess.run(["gh", *args], cwd=ROOT, text=True, encoding="utf8",
                            capture_output=capture, timeout=300)
    if result.returncode:
        raise RuntimeError((result.stderr or "").strip() or f"GitHub CLI exited with {result.returncode}")
    return result.stdout


def collect(directory, commit, value):
    verified = []
    for platform in PLATFORMS:
        folder = directory / ARTIFACT[platform]
        name = zip_name(value, platform)
        package = folder / name
        record = json.loads((folder / "build.json").read_text("utf8"))
        expected = {"platform": platform, "commit": commit, "version": value,
                    "file": name, "sha256": sha256(package)}
        if record != expected:
            raise ValueError(f"Artifact provenance or checksum mismatch: {name}")
        verified.append((package, expected["sha256"]))
    return verified


def stage(repo, run_id, notes, draft, artifacts=None):
    run = json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}", capture=True))
    info = json.loads(gh("repo", "view", repo, "--json", "nameWithOwner,defaultBranchRef",
                         capture=True))
    branch = info["defaultBranchRef"]["name"]
    if (run["conclusion"] != "success" or run["event"] != "workflow_dispatch"
            or run["path"] != WORKFLOW or run["head_branch"] != branch
            or run["head_repository"]["full_name"] != info["nameWithOwner"]):
        raise ValueError("Select a successful release workflow from this repository's default branch")
    commit = run["head_sha"]
    value = gh("api", f"repos/{repo}/contents/VERSION?ref={commit}",
               "-H", "Accept: application/vnd.github.raw+json", capture=True).strip()
    parse_version(value)
    tag = f"v{value}"
    output = ROOT / "releases" / tag / f"run-{run_id}"
    if draft:
        tags = gh("api", f"repos/{repo}/git/matching-refs/tags/{tag}", capture=True)
        if any(ref["ref"] == f"refs/tags/{tag}" for ref in json.loads(tags)):
            raise ValueError(f"{tag} already exists. Choose a fresh version.")
    with TemporaryDirectory(prefix="DesktopPet-release-") as temp:
        folder = Path(temp) if artifacts is None else artifacts
        if artifacts is None:
            gh("run", "download", str(run_id), "--repo", repo,
               "--pattern", "windows-x64", "--pattern", "macos-arm64", "--dir", str(folder))
        verified = collect(folder, commit, value)
        output.mkdir(parents=True, exist_ok=True)
        for package, digest in verified:
            destination = output / package.name
            if destination.exists():
                if sha256(destination) != digest:
                    raise ValueError(f"Existing package differs: {destination}")
            else:
                with package.open("rb") as source, destination.open("xb") as target:
                    shutil.copyfileobj(source, target)
        (output / "SHA256SUMS.txt").write_text(
            "".join(f"{digest}  {package.name}\n" for package, digest in verified),
            encoding="ascii", newline="\n")
        (output / "BUILD.json").write_text(
            json.dumps({"version": value, "commit": commit, "action_run": run["html_url"]},
                       indent=2) + "\n", encoding="utf8")
    print(output)
    if draft:
        gh("release", "create", tag, *(str(output / p.name) for p, _ in verified),
           str(output / "SHA256SUMS.txt"), str(output / "BUILD.json"), "--repo", repo,
           "--target", commit, "--title", f"Bo-Pet {tag}", "--draft", "--notes-file", str(notes))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id", type=int)
    parser.add_argument("--repo", default="Mathematik2357/Bo-Pet")
    parser.add_argument("--draft", action="store_true")
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--artifacts", type=Path, help="Parent directory of the two extracted CI artifacts")
    args = parser.parse_args()
    if args.draft and (args.notes is None or not args.notes.is_file()):
        parser.error("--draft requires --notes with a release notes file")
    try:
        stage(args.repo, args.run_id, args.notes.resolve() if args.notes else None,
              args.draft, args.artifacts.resolve() if args.artifacts else None)
    except (ValueError, OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
