# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Start an isolated, local camera-location investigation for one photograph."""

import argparse
from pathlib import Path
import subprocess
import tempfile


GEO_ROOT = Path(__file__).resolve().parents[1] / "geo-sleuth"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("photo", type=Path)
    parser.add_argument("--no-ocr", action="store_true", help="Skip local text recognition")
    args = parser.parse_args()
    photo = args.photo.expanduser().resolve()
    if not photo.is_file():
        parser.error(f"Photo not found: {photo}")

    case = Path(tempfile.mkdtemp(prefix="photography-weather-")).resolve()
    print(f"Case directory: {case}\nGEO_ROOT: {GEO_ROOT}", flush=True)
    scripts = GEO_ROOT / "scripts"
    subprocess.run(
        ["uv", "run", str(scripts / "board.py"), "init", "--photo", str(photo)],
        cwd=case, check=True,
    )
    command = ["uv", "run", str(scripts / "intake.py"), str(photo),
               "--out-dir", "intake", "--no-rev"]
    if args.no_ocr:
        command.append("--no-ocr")
    result = subprocess.run(command, cwd=case)
    report = case / "intake" / "intake.md"
    if report.is_file():
        print(f"Local evidence: {report}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
