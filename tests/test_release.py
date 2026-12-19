"""Offline checks for the version and artifact upload boundary."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.release import ARTIFACT, collect
from tools.release_version import PLATFORMS, mac_build_number, parse_version, sha256, zip_name


class ReleaseTest(unittest.TestCase):
    def test_version_metadata(self):
        self.assertEqual(parse_version("1.1.2"), (1, 1, 2))
        self.assertEqual(mac_build_number("1.1.2"), "11101.1.2")
        for value in ("v1.1.2", "1.01.2", "1.1.2-rc.1", "1.65536.0", "1.2\n"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parse_version(value)

    def test_same_build_and_checksum(self):
        commit = "1" * 40
        version = "1.1.2"
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for platform in PLATFORMS:
                platform_dir = folder / ARTIFACT[platform]
                platform_dir.mkdir()
                package = platform_dir / zip_name(version, platform)
                package.write_bytes(platform.encode("ascii"))
                manifest = platform_dir / "build.json"
                record = {"version": version, "platform": platform, "commit": commit,
                          "file": package.name, "sha256": sha256(package)}
                manifest.write_text(json.dumps(record), encoding="utf8")
            self.assertEqual(len(collect(folder, commit, version)), 2)
            record["commit"] = "2" * 40
            manifest.write_text(json.dumps(record), encoding="utf8")
            with self.assertRaisesRegex(ValueError, "provenance"):
                collect(folder, commit, version)
            record["commit"] = commit
            manifest.write_text(json.dumps(record), encoding="utf8")
            package.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "checksum"):
                collect(folder, commit, version)


if __name__ == "__main__":
    unittest.main()
