"""Who is using this copy of the app.

An *annotator* fetches the shared clips, labels them and uploads the labels.
An *admin* does everything before that (reads the videos, checks the data,
makes and shares the clips) and does not annotate.

The role is one line in local.toml: `role = "admin"`. `admin.bat` writes it.
Without that line the person is an annotator. It is a setting, not a lock:
the code is on every computer, so a password would stop nobody.
"""

ADMIN = "admin"
ANNOTATOR = "annotator"


def of(local: dict | None) -> str:
    """The role set in local.toml; an annotator unless it says admin."""
    return ADMIN if (local or {}).get("role") == ADMIN else ANNOTATOR


def is_admin(local: dict | None) -> bool:
    return of(local) == ADMIN
