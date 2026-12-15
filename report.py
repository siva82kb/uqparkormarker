"""Write the report on a participant's videos: what their timestamps show.

    uv run python report.py                the participant named in local.toml
    uv run python report.py Pxx            another participant folder

Two files are written to data4annotation/<participant>/report/:

    videos.csv          one row for each video (see parkour/video_report.py)
    videos.html         the same as a table, and a frame-rate plot for each video

The timestamps are taken from the reading saved on this computer. If there
is none, the videos are read from the study folder first, which is slow.
Nothing is changed in the study folder. All the logic is in the parkour package.
"""

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from parkour import clipset, config, loader, video_report, video_report_page

REPORT_DIR = "report"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("subject", nargs="?", help="participant folder; an annotator's computer has one in local.toml; the admin must name it")
    args = parser.parse_args()

    local, study = config.load_local() or {}, config.load_study()
    subject = args.subject or local.get("subject")
    if not (subject and local.get("source_dir")):
        print("local.toml must name the study folder, and a participant must be given or named there.")
        return 1

    subject_dir = Path(local["source_dir"]) / subject
    if loader.cached(subject_dir) is None:
        print(f"No saved reading of {subject}. Reading the videos from the study folder...")
    try:
        recording = loader.fetch(subject_dir, study["source"]["utc_offset_hours"],
                                 lambda done, total: print(f"  {done} of {total} videos", end="\r"))
    except OSError as problem:
        print(f"The videos could not be read: {problem}")
        return 1

    rows = video_report.build(recording.videos, study)
    folder = clipset.folder(subject) / REPORT_DIR
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "videos.csv", "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=video_report.columns())
        writer.writeheader()
        writer.writerows(video_report.as_text(row) for row in rows)
    made_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    (folder / "videos.html").write_text(
        video_report_page.render(subject, rows, made_at,
                                 limit_ms=study["timing"]["max_step_seconds"] * 1000,
                                 belongs_to="The earlier set. Not part of any cycle or check."),
        encoding="utf-8")

    print(f"{len(rows)} videos of {subject}. Written:")
    print(f"  {folder / 'videos.csv'}")
    print(f"  {folder / 'videos.html'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
