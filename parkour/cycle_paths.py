"""Where a cycle's files are: the same layout on this computer and on the RDM.

Everything the cycles make is in one folder, named by `folder` under
`[cycle]` in study.toml. It exists twice, with the same contents:

    data4annotation/<folder>/       on this computer, where the app works
    <study folder>/<folder>/        on the RDM, kept in step with it (mirror.py)

Inside it:

    cycles.csv                      the history of cycles (cycle_history.py)
    cycle-archive/                  zips of archived cycles
    cycles/<name>/                  one folder for each cycle
        checks/<date-time>/         the data checks (check.py, check_job.py)
        readings/<Pxx>/             the timestamps read from a participant's videos
        jumps/<Pxx>/                the jump videos and their sensor data, for the jump page (jumps.py)
        clips/<Pxx>/                the clips               (after step 4; not built)
        ratings/                    the annotators' results (not built)

The current cycle is `name` under `[cycle]` in study.toml. The earlier set
(made before cycles existed) is not in this folder and is never touched from
here: it stays in data4annotation/<Pxx>/ and in the `[share]` folder.
"""

from pathlib import Path

from . import config

CYCLES_DIR, CHECKS_DIR, READINGS_DIR, ARCHIVE_DIR = "cycles", "checks", "readings", "cycle-archive"
JUMPS_DIR = "jumps"
HISTORY_FILE = "cycles.csv"


def name(study: dict) -> str:
    """The current cycle's name. It becomes a folder name, so it must be
    plain: letters, digits, dash, underscore."""
    given = str(study["cycle"]["name"]).strip()
    if not given or not all(c.isalnum() or c in "-_" for c in given):
        raise ValueError("name under [cycle] in study.toml must be letters, digits, - or _")
    return given


def local_home(study: dict) -> Path:
    """The cycles' folder on this computer."""
    return config.CLIPS_ROOT / study["cycle"]["folder"]


def rdm_home(source: Path, study: dict) -> Path:
    """The cycles' folder on the RDM, inside the study folder."""
    return Path(source) / study["cycle"]["folder"]


def cycle_dir(home: Path, cycle_name: str) -> Path:
    """One cycle's folder inside a cycles' folder (on this computer or the RDM)."""
    return Path(home) / CYCLES_DIR / cycle_name


def checks(study: dict) -> Path:
    """The current cycle's data checks, on this computer."""
    return cycle_dir(local_home(study), name(study)) / CHECKS_DIR


def readings(study: dict) -> Path:
    """The current cycle's readings of the videos, on this computer."""
    return cycle_dir(local_home(study), name(study)) / READINGS_DIR


def jumps(study: dict) -> Path:
    """The current cycle's jump videos and sensor data, on this computer."""
    return cycle_dir(local_home(study), name(study)) / JUMPS_DIR
