"""Offline source regression, one isolated process per suite."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def main():
    suites = sorted((ROOT / "tests").glob("test_*.py"))
    if not suites:
        raise SystemExit("No tests found")
    if sys.platform == "win32":
        suites.append(ROOT / "tests/windows_regression.py")

    failures = []
    for test in suites:
        print(f"== {test.name} ==", flush=True)
        with TemporaryDirectory(prefix="DesktopPet-") as profile:
            env = dict(os.environ, DESKTOPPET_DATA_DIR=profile, PYTHONUTF8="1")
            for key in ("PYTHONOPTIMIZE", "PYTHONPATH", "DEEPSEEK_API_KEY", "OPENAI_API_KEY"):
                env.pop(key, None)
            if test.name == "windows_regression.py":
                env.pop("QT_QPA_PLATFORM", None)
            try:
                subprocess.run([sys.executable, "-B", str(test)], check=True,
                               cwd=ROOT, env=env, timeout=300)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
                print(error, file=sys.stderr)
                failures.append(test.name)
    print(f"{len(suites)-len(failures)}/{len(suites)} suites passed")
    if failures:
        raise SystemExit("Failed: " + ", ".join(failures))


if __name__ == "__main__":
    main()
