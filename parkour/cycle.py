"""The four steps every participant's data goes through, and how far they are.

    1. Complete check     2. Clean-up     3. Admin approval     4. Clip generation

They are done in this order, for all participants together, and a step
cannot start before the one before it is finished (PLAN.md, section 11).
Only the most recent complete check counts, and only if it was made with the
rules now in study.toml.

Steps 2 to 4 belong to one check, named by its ID (the date and time it was
started). Each records that ID with what it makes: clean-up says which check
its decisions were made against, approval which check and clean-up were
approved, clip generation which check the clips came from. A step is refused
if the steps before it belong to another check, and a new check in the cycle
makes the later steps of the earlier check count no longer. Every page of a
step names the check's ID.

Clean-up and approval are not built yet, so today clip generation is always
locked. It is the last step and the costly one: done once, for all
participants, only after every participant has been through steps 1 to 3.

One pass through the steps is a *cycle*. Where a cycle's files are kept is
in cycle_paths.py, the history of cycles in cycle_history.py. What was made
before cycles existed (the *earlier set*: the clips already labelled) is
kept apart and never changed.
"""

from dataclasses import dataclass

from . import check

NAMES = ("Complete check", "Clean-up", "Admin approval", "Clip generation")


@dataclass
class Step:
    number: int
    name: str
    done: bool
    note: str               # where it stands, in a few words


def check_done(study: dict, running: bool) -> bool:
    """Is the most recent check complete, and made with the present rules?"""
    return check.standing(study, running) == "complete" and not check.out_of_date(study)


def cleanup_done() -> bool:
    return False            # what clean-up covers has not been decided


def approved() -> bool:
    return False            # comes after clean-up; not built


def may_generate(study: dict, running: bool) -> bool:
    """May clips be generated? Only when the three steps before are done."""
    return check_done(study, running) and cleanup_done() and approved()


def steps(study: dict, running: bool) -> list[Step]:
    """The four steps with where each stands, for the admin's home page."""
    standing = check.standing(study, running)
    last = check.latest()
    if check_done(study, running):
        about_check = f"Done on {last.finished_at.strftime('%d %B %Y').lstrip('0')}"
    elif standing == "complete":
        about_check = "Out of date: the rules have changed since"
    else:
        about_check = {"running": "Running now", "stopped": "Started, not finished",
                       "stopped_rules": "Started, not finished"}.get(standing, "Not done")
    return [
        Step(1, NAMES[0], check_done(study, running), about_check),
        Step(2, NAMES[1], cleanup_done(), "Not defined yet"),
        Step(3, NAMES[2], approved(), "Waits for clean-up"),
        Step(4, NAMES[3], False, "Locked until steps 1 to 3 are done"),
    ]
