"""What this running copy of the app says about itself.

`run.bat` asks before it starts anything: is the app's port already in use,
and if so, by which copy? A second double-click on the same copy should only
open the browser. A copy in a different folder is another matter: the person
is told where it runs from and asked whether to close it.
"""

import os

from . import check_job, config, extract, loader, shared_ratings, transfer

NAME = "uq-parkour-annotator"       # how run.bat knows it is this app at all


def busy() -> str:
    """Slow work this copy is in the middle of, in words, or "" if none.
    Closing the copy cuts this work off; it carries on at the next start."""
    doing = []
    if loader._progress.state == "running":
        doing.append("reading the videos")
    if extract._progress.state == "running":
        doing.append("generating clips")
    if transfer._progress.state == "running":
        doing.append("uploading clips" if transfer._progress.kind == "upload"
                     else "downloading clips")
    if check_job.running() is not None:
        doing.append("checking the data")
    if shared_ratings._running:
        doing.append("uploading labels")
    return " and ".join(doing)


def busy_for() -> str:
    """The participant that slow work is under way for, or "" if there is no
    such work or it is for every participant (a data check)."""
    if loader._progress.state == "running" and loader.reading() is not None:
        return loader.reading().name
    if extract._progress.state == "running":
        return extract._progress.subject
    if transfer._progress.state == "running":
        return transfer._progress.subject
    return ""


def describe() -> dict:
    """The app's name, the folder this copy runs from, its process number
    (so that it can be closed) and what it is busy with."""
    return {"app": NAME, "folder": str(config.ROOT), "pid": os.getpid(), "busy": busy()}
