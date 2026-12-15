"""Make the presentation on the problems in the data.

    uv run python slides.py                the participant named in local.toml
    uv run python slides.py Pxx            another participant folder
    uv run python slides.py --no-render    only refresh the numbers and figures

It does three things:

1. Works out the report on the participant's videos (as report.py does) and
   writes the numbers, a table and the figures the slides use into
   presentation/ (see parkour/slides.py).
2. Has Quarto turn presentation/data-problems.qmd into one HTML file that
   holds everything it needs.
3. Copies that file to static/slides/data-problems.html, where the app's
   Docs page links to it. The same file can be copied anywhere and opened
   with a double-click.

Quarto is needed for step 2 only, on the computer that makes the slides.
"""

import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

from parkour import check, config, loader, recording_store, slides, video_report
from parkour import cycle_paths as paths

FOLDER = config.ROOT / "presentation"
SOURCE = "data-problems.qmd"
RENDERED = FOLDER / "_output" / "data-problems.html"
PUBLISHED = config.ROOT / "static" / "slides" / "data-problems.html"
QUARTO_USUAL_PLACE = Path(r"C:\Program Files\Quarto\bin\quarto.exe")


def _source(study: dict) -> str:
    """Which cycle and check the saved readings belong to, for the pictures
    that sum up all participants."""
    latest = check.latest()
    return f"cycle {study['cycle']['name']}" + (f"  ·  check {latest.stamp}" if latest else "")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("subject", nargs="?", help="participant folder; an annotator's computer has one in local.toml; the admin must name it")
    parser.add_argument("--no-render", action="store_true", help="do not run Quarto")
    args = parser.parse_args()

    local, study = config.load_local() or {}, config.load_study()
    subject = args.subject or local.get("subject")
    if not (subject and local.get("source_dir")):
        print("local.toml must name the study folder, and a participant must be given or named there.")
        return 1
    try:
        recording = loader.fetch(Path(local["source_dir"]) / subject, study["source"]["utc_offset_hours"])
    except OSError as problem:
        print(f"The videos could not be read: {problem}")
        return 1

    rows = video_report.build(recording.videos, study)
    # The example of a gap and catch-up is looked for in every participant the
    # current cycle's check has read (saved on this computer; nothing is read
    # from the study folder here), as well as in this one.
    sessions = {subject: recording.videos}
    readings = paths.readings(study)
    for folder in sorted(readings.iterdir()) if readings.is_dir() else []:
        read = recording_store.load(Path(local["source_dir"]) / folder.name, readings)
        if read is not None and folder.name != subject:
            sessions[folder.name] = read.videos
    values = slides.write(FOLDER, subject, rows, recording.videos, study,
                          datetime.now().strftime("%d %B %Y").lstrip("0"), sessions, _source(study))
    print(f"Numbers and figures for {subject} written to {FOLDER} ({len(values)} numbers).")
    if args.no_render:
        return 0

    quarto = shutil.which("quarto") or (str(QUARTO_USUAL_PLACE) if QUARTO_USUAL_PLACE.exists() else None)
    if quarto is None:
        print("Quarto was not found, so the slides were not made. Install Quarto and run this again.")
        return 1
    done = subprocess.run([quarto, "render", SOURCE], cwd=FOLDER)
    if done.returncode or not RENDERED.exists():
        print("Quarto did not make the slides. See its messages above.")
        return 1
    PUBLISHED.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(RENDERED, PUBLISHED)
    print(f"Slides: {PUBLISHED}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
