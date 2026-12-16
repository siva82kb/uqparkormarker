"""Flask routes only. All logic lives in the parkour package."""

import os
import sys
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, jsonify, redirect, render_template, request,
                   send_file, url_for)

from parkour import (admin_lock, annotations, check, check_job, clipset, config, cycle, cycle_history, dataset, devreload, docs, extract, fmt,
                     instance, jumps, loader, participants, roles, share, shared_ratings, summary, timing_report, transfer)

from parkour import cycle_paths as paths

app = Flask(__name__)
app.add_template_filter(fmt.duration, "duration")
app.add_template_filter(fmt.share, "share")
app.add_template_filter(fmt.clock, "clock")
app.add_template_filter(fmt.clip_number, "clip_number")


@app.context_processor
def _who():
    """Every page can show who is signed in. An annotator works on one
    participant (`subject` in local.toml) and sees its name; the admin has no
    one participant, so each of the admin's pages names its own."""
    local = config.load_local() or {}
    admin = roles.is_admin(local)
    return {"rater": local.get("name"), "is_admin": admin,
            "open_subject": None if admin else local.get("subject")}


def only(role: str):
    """Keep a page for one role (see parkour/roles.py). Anyone else is sent
    to the home page, which opens what their own role may do."""
    def guard(view):
        @wraps(view)
        def guarded(*args, **kwargs):
            if roles.of(config.load_local()) != role:
                return redirect(url_for("home"))
            return view(*args, **kwargs)
        return guarded
    return guard


@app.context_processor
def _developer_mode():
    """In developer mode, pages are told where to ask whether files changed."""
    return {"dev_stamp_url": url_for("dev_stamp") if app.config.get("DEV") else None}


@app.route("/dev/stamp")
def dev_stamp():
    """Developer mode only: a value that changes when the app's files change."""
    if not app.config.get("DEV"):
        abort(404)
    return jsonify(stamp=devreload.stamp())


@app.route("/whoami")
def whoami():
    """For run.bat: which copy of the app is answering on this port."""
    return jsonify(instance.describe())


def _setup():
    """For an annotator: (local settings, study settings, the source folder
    of the participant named in local.toml), or None if not set up."""
    local = config.load_local()
    if not (local and local.get("source_dir") and local.get("subject")):
        return None
    return local, config.load_study(), Path(local["source_dir"]) / local["subject"]


def _recording(setup):
    """(recording, None) once the videos are read; else (None, a progress page)."""
    local, study, subject_dir = setup
    recording = loader.cached(subject_dir)
    if recording is not None:
        return recording, None
    loader.start(subject_dir, study["source"]["utc_offset_hours"])
    return None, render_template(
        "loading.html", subject=subject_dir.name, source=subject_dir,
        progress=loader.snapshot(),
    )


def _is_set_up(local: dict | None) -> bool:
    """Is an annotator's computer set up: study folder and participant?"""
    return bool(local and local.get("source_dir") and local.get("subject"))


def _participant(subject: str):
    """For the admin's pages, which name their participant in the address.

    Returns ((local settings, study settings, the participant's source
    folder), None), or (None, where to go instead). A name that is not a
    participant whose videos the app can read is "not found".
    """
    local = config.load_local()
    if not local.get("source_dir"):
        return None, redirect(url_for("setup_page"))
    study = config.load_study()
    try:
        row = participants.find(Path(local["source_dir"]), share.root(local, study), subject)
    except share.Unreachable:
        return None, render_template("unreachable.html", folder=local["source_dir"])
    if row is None or not row.usable:
        abort(404)
    return (local, study, Path(local["source_dir"]) / subject), None


def _busy_elsewhere(subject: str) -> bool:
    """Is slow work under way that is not for this participant? One slow job
    runs at a time, so a second one must wait."""
    return bool(instance.busy()) and instance.busy_for() != subject


def _wait_your_turn(subject: str):
    """Back to the table, which says why this participant was not started."""
    return redirect(url_for("participants_page", refused=subject))


def _nothing_yet(subject: str):
    """Back to the table, which says there is nothing to look at for this
    participant yet. The admin's pages show what has been made; they do not
    read videos themselves. That is the data check's job (parkour/cycle.py)."""
    return redirect(url_for("participants_page", not_yet=subject))


def _may_generate(study: dict) -> bool:
    return cycle.may_generate(study, check_job.running() is not None)


def _cycle_settled(local: dict, study: dict):
    """What every admin page that shows cycle material does first. None when
    all is in order. Otherwise the page to show in its place:

    - the admin's name has not been given yet (it goes on the lock and in
      the history);
    - the RDM is out of reach, or another admin is at work, and the cycle in
      study.toml has changed, so the history cannot be brought up to date;
    - a cycle used before was returned to, which archives what it holds:
      the admin is asked to confirm (cycle_history).
    """
    if not local.get("name"):
        return redirect(url_for("admin_name_page"))
    source = Path(local["source_dir"])
    try:
        if cycle_history.note(study, source, local["name"]) == "confirm":
            name = paths.name(study)
            return render_template("cycle_return.html", name=name, held=cycle_history.holding(study, name),
                                   archive_dir=f"{study['cycle']['folder']}/{paths.ARCHIVE_DIR}")
    except share.Unreachable:
        return render_template("unreachable.html", folder=local["source_dir"])
    except admin_lock.Held as held:
        return render_template("admin_at_work.html", lock=held.lock, wanted="change the cycle")
    return None


@app.route("/admin/name", methods=["GET", "POST"])
@only(roles.ADMIN)
def admin_name_page():
    """Ask the admin's name once and keep it in local.toml, as `name`: the
    same line an annotator's name is kept in, since `role` already says what
    the person does. It is written on the admin lock and in the history of
    cycles, so that others can see who did what."""
    local = config.load_local()
    if local.get("name"):
        return redirect(url_for("home"))
    typed = request.form.get("name", "").strip()
    if request.method == "POST" and typed:
        config.set_local("name", typed[:60])
        return redirect(url_for("home"))
    return render_template("admin_name.html", typed=typed, missing=request.method == "POST")


@app.route("/")
def home():
    """Open on the page that matches the person's role and the state of the clips.

    The admin goes to the table of participants. An annotator goes to the clips on this computer; if there are none, the
    shared clips on the RDM are fetched; if there are none there either,
    nothing is ready and the app says so.
    """
    local = config.load_local()
    if roles.is_admin(local):       # the admin needs the study folder only
        return redirect(url_for("participants_page" if local.get("source_dir") else "setup_page"))
    if not _is_set_up(local):
        return redirect(url_for("setup_page"))
    subject = local["subject"]
    state = clipset.state(subject)
    if state == "complete":
        # The rater's name is asked only now, when labelling is about to
        # start; nothing before this needs it.
        return redirect(url_for("annotate_page" if local.get("name") else "signin_page"))
    if state == "partial":
        return render_template("not_ready.html", subject=subject)
    try:
        on_rdm = share.shared_id(share.root(local, config.load_study()), subject)
    except share.Unreachable:
        return render_template("unreachable.html", folder=local["source_dir"])
    if not on_rdm:
        return render_template("not_ready.html", subject=subject)
    return redirect(url_for("fetch_page"))


@app.route("/setup", methods=["GET", "POST"])
def setup_page():
    """First start: ask where the study folder is, and settle the participant.

    An annotator is offered the participants whose clips are shared on the
    RDM (taken by itself if there is only one); if none is shared, nothing
    is ready and nothing is saved. The admin is asked for the study folder
    only, and chooses a participant later, from the table of participants.
    """
    local = config.load_local()
    admin = roles.is_admin(local)
    if _is_set_up(local) or (admin and local.get("source_dir")):
        return redirect(url_for("home"))
    typed = request.form.get("folder", "").strip().strip('"')
    chosen = request.form.get("subject", "")
    values = dict(typed=typed, problem=None, kind=None, names=[])
    if request.method == "POST" and typed:
        source = Path(typed)
        try:
            if not share.reachable(source):
                raise share.Unreachable
            if admin:
                config.set_local("source_dir", str(source))
                return redirect(url_for("home"))
            kind, names = share.candidates(source, source / config.load_study()["share"]["folder"])
        except share.Unreachable:
            values["problem"] = "unreachable"
            return render_template("setup.html", **values)
        if kind == "shared" and not names:          # an annotator, and nothing is shared yet
            return render_template("not_ready.html", subject=None)
        if len(names) == 1 and kind == "shared":
            chosen = names[0]
        if chosen in names and (kind == "shared" or dataset.has_videos(source, chosen)):
            config.set_local("source_dir", str(source))
            config.set_local("subject", chosen)
            return redirect(url_for("home"))
        values.update(kind=kind, names=names,
                      problem="no_videos" if chosen in names else
                              "nobody" if not names else None)
    elif request.method == "POST":
        values["problem"] = "empty"
    return render_template("setup.html", **values)


# ---- The admin's home: every participant and where it stands ----

@app.route("/participants", methods=["GET", "POST"])
@only(roles.ADMIN)
def participants_page():
    """One row for each participant in the study folder. What the RDM said
    is saved and reused; POST ("Look again") asks it afresh."""
    local = config.load_local()
    if not local.get("source_dir"):
        return redirect(url_for("setup_page"))
    try:
        rows, asked_at = participants.overview(
            Path(local["source_dir"]), share.root(local, config.load_study()),
            fresh=request.method == "POST")
    except share.Unreachable:
        return render_template("unreachable.html", folder=local["source_dir"])
    if request.method == "POST":
        return redirect(url_for("participants_page"))       # so a reload does not ask again
    study = config.load_study()
    if (unsettled := _cycle_settled(local, study)) is not None:
        return unsettled
    last = check.latest()
    counts = cycle.check_done(study, check_job.running() is not None)
    return render_template("participants.html", asked_at=asked_at,
                           rows=participants.in_cycle(rows, Path(local["source_dir"]), study, last, counts),
                           earlier=participants.earlier(rows),
                           cycle_name=paths.name(study), cycles_folder=study["cycle"]["folder"],
                           returned=request.args.get("returned"),
                           busy=instance.busy(), busy_for=instance.busy_for(),
                           steps=cycle.steps(study, check_job.running() is not None),
                           not_yet=request.args.get("not_yet"),
                           refused=request.args.get("refused"),
                           check_standing=check.standing(study, check_job.running() is not None),
                           last_check=check.latest(), check_out_of_date=check.out_of_date(study))


@app.route("/participants/<subject>")
@only(roles.ADMIN)
def participant_page(subject: str):
    """Where "View" leads: the participant's clips if some have been planned,
    else its data summary. Nothing is remembered: the address says which
    participant a page is about."""
    page = "summary_page" if clipset.state(subject) == "none" else "generate_page"
    return redirect(url_for(page, subject=subject))


@app.route("/cycles")
@only(roles.ADMIN)
def cycles_page():
    """The history of cycles, and what this computer holds for each."""
    local, study = config.load_local(), config.load_study()
    if not local.get("source_dir"):
        return redirect(url_for("setup_page"))
    if (unsettled := _cycle_settled(local, study)) is not None:
        return unsettled
    # Looking at the history does not need the RDM: if it does not answer,
    # the copy on this computer is shown, and the page says so.
    try:
        entries, from_copy = cycle_history.entries(study, Path(local["source_dir"])), False
    except share.Unreachable:
        entries, from_copy = cycle_history.entries(study, None), True
    held = cycle_history.holdings(study)
    asked = request.args.get("archive")         # a cycle the admin asked to archive
    return render_template("cycles.html", entries=entries, holdings=held, name=paths.name(study),
                           asked=next((h for h in held if h.name == asked and not h.current and not h.empty), None),
                           wrong_name=bool(request.args.get("wrong")), from_copy=from_copy,
                           busy=bool(request.args.get("busy")), synced=request.args.get("synced"),
                           synced_at=cycle_history.synced_at(study),
                           folder=study["cycle"]["folder"], kept_here=paths.local_home(study),
                           archive_dir=f"{study['cycle']['folder']}/{paths.ARCHIVE_DIR}")


def _cycle_work(work, done_page: str = "cycles_page", **said):
    """Do something that changes the cycles' folder, and say what came of it:
    the RDM out of reach, another admin at work, or on to `done_page`."""
    local = config.load_local()
    try:
        result = work(config.load_study(), Path(local["source_dir"]), local.get("name", ""))
    except share.Unreachable:
        return render_template("unreachable.html", folder=local["source_dir"])
    except admin_lock.Held as held:
        return render_template("admin_at_work.html", lock=held.lock, wanted=said.get("wanted", "do this"))
    return redirect(url_for(done_page, **{k: v(result) for k, v in said.get("tell", {}).items()}))


@app.route("/cycles/return", methods=["POST"])
@only(roles.ADMIN)
def cycles_return():
    """The admin has confirmed returning to a cycle used before: what it
    holds is archived, and the cycle starts afresh."""
    return _cycle_work(cycle_history.return_to, "participants_page", wanted="return to the cycle",
                       tell={"returned": lambda zip_name: zip_name or "nothing"})


@app.route("/cycles/archive", methods=["POST"])
@only(roles.ADMIN)
def cycles_archive():
    """Archive a cycle that is not the current one. The cycle's name has to
    be typed, as a check against a slip."""
    name = request.form.get("name", "")
    if request.form.get("typed", "").strip() != name:
        return redirect(url_for("cycles_page", archive=name, wrong=1))
    if check_job.running() is not None:
        return redirect(url_for("cycles_page", busy=1))
    return _cycle_work(lambda study, source, admin: cycle_history.archive(study, source, admin, name),
                       wanted="archive the cycle")


@app.route("/cycles/sync", methods=["POST"])
@only(roles.ADMIN)
def cycles_sync():
    """Carry what is new between the cycles' folder here and on the RDM."""
    if check_job.running() is not None:         # the check syncs as it goes
        return redirect(url_for("cycles_page", busy=1))
    return _cycle_work(lambda study, source, admin: cycle_history.sync(study, source),
                       wanted="sync", tell={"synced": lambda carried: f"{carried.up} up, {carried.down} down"})


# ---- The data check: every participant, under one set of rules ----

@app.route("/check", methods=["GET", "POST"])
@app.route("/check/<stamp>")
@only(roles.ADMIN)
def check_page(stamp: str | None = None):
    """GET: what the Check button leads to. It shows the check that is
    running, or asks what to do: continue the last check if it was cut off,
    or start a new one. With a date and time, it shows that check.
    POST: the answer. `choice` is "continue" or "new"."""
    local, study = config.load_local(), config.load_study()
    if not local.get("source_dir"):
        return redirect(url_for("setup_page"))
    if (unsettled := _cycle_settled(local, study)) is not None:
        return unsettled
    standing = check.standing(study, check_job.running() is not None)

    if request.method == "POST":
        choice = request.form.get("choice")
        if standing == "running":
            return redirect(url_for("check_page"))
        if other := instance.busy():            # reading videos, generating or uploading
            return redirect(url_for("check_page", refused=other))
        if not share.reachable(Path(local["source_dir"])):
            return render_template("unreachable.html", folder=local["source_dir"])
        if choice not in ("continue", "new") or (choice == "continue" and standing != "stopped"):
            abort(400)
        # One admin works in the cycles' folder at a time (admin_lock). Look
        # before a new check's folder is made, so that none is left empty.
        take_over = bool(request.form.get("take_over"))
        try:
            held = admin_lock.read(paths.rdm_home(local["source_dir"], study))
            if held and not held.is_mine(local["name"]) and not (held.abandoned and take_over):
                raise admin_lock.Held(held)
            chosen = check.latest() if choice == "continue" else check.new(
                study, read_again=bool(request.form.get("read_again")))
            check_job.start(chosen, Path(local["source_dir"]), share.root(local, study), study,
                            admin=local["name"], take_over=take_over)
        except admin_lock.Held as at_work:
            return render_template("admin_at_work.html", lock=at_work.lock, wanted="start a check",
                                   retry=url_for("check_page"), choice=choice,
                                   read_again=request.form.get("read_again"))
        except OSError:
            return render_template("unreachable.html", folder=local["source_dir"])
        return redirect(url_for("check_page"))

    checks = check.every()
    last = checks[0] if checks else None
    shown = check.find(stamp) if stamp else last
    if stamp and shown is None:
        abort(404)
    return render_template(
        "check.html", standing=standing, last=last, shown=shown, checks=checks,
        stopping=check_job.stopping(),
        on_rdm=(f"{study['cycle']['folder']}/{paths.CYCLES_DIR}/{paths.name(study)}/"
                f"{paths.CHECKS_DIR}/{shown.stamp}") if shown else None,
        cycle_name=paths.name(study),
        lines=shown.lines() if shown else [], out_of_date=check.out_of_date(study),
        refused=request.args.get("refused"))


@app.route("/check/details/<subject>")
@only(roles.ADMIN)
def check_details(subject: str):
    """A participant's detailed summary from the current check: the most
    recent one. Summaries of earlier checks are not offered."""
    local, study = config.load_local(), config.load_study()
    current = check.latest()
    file = check_job.details(current, Path(local["source_dir"]), subject, study) if current else None
    if file is None:
        abort(404)
    return send_file(file, mimetype="text/html", max_age=0)


@app.route("/check/stop", methods=["POST"])
@only(roles.ADMIN)
def check_stop():
    """Stop the check that is running. It stops at the next file; the
    participants already done are kept and the check can be continued."""
    check_job.stop()
    return redirect(url_for("check_page"))


@app.route("/check/status")
@only(roles.ADMIN)
def check_status():
    """For the check page while a check runs: the log lines from `from` on."""
    current = check_job.running() or check.latest()
    if current is None:
        return jsonify(running=False, lines=[], next=0, done="")
    start = request.args.get("from", 0, type=int)
    lines = current.lines(start)
    total = len(current.subjects) if current.subjects is not None else "…"
    return jsonify(running=check_job.running() is not None, stopping=check_job.stopping(),
                   lines=lines, next=start + len(lines), done=f"{len(current.done)} of {total}")


# ---- The jump page: a jump video with the sensor data under it ----

def _jump(subject: str, name: str | None = None):
    """For the jump page's addresses: (local, study, the video named), for a
    participant the current check has finished. Anything else is not found."""
    local, study = config.load_local(), config.load_study()
    if not local.get("source_dir") or subject not in jumps.finished():
        abort(404)
    video = jumps.find(Path(local["source_dir"]), subject, study, name) if name else None
    if name and video is None:
        abort(404)
    return local, study, video


@app.route("/jumps")
@app.route("/jumps/<subject>")
@only(roles.ADMIN)
def jumps_page(subject: str | None = None):
    """One jump video of one participant, played with one sensor's data
    under it. Only participants the current check has finished are offered.
    Opening the page reads nothing from the study folder: a jump is read
    once, when the page asks for it (jumps_prepare), and kept."""
    local, study = config.load_local(), config.load_study()
    if not local.get("source_dir"):
        return redirect(url_for("setup_page"))
    if (unsettled := _cycle_settled(local, study)) is not None:
        return unsettled
    names, current = jumps.finished(), check.latest()
    if subject is None and names:
        return redirect(url_for("jumps_page", subject=names[0]))
    if subject is not None and subject not in names:
        abort(404)
    groups = jumps.videos(Path(local["source_dir"]), subject, study) if subject else {"start": [], "end": []}
    which = request.args.get("jump") if request.args.get("jump") in groups else "start"
    video = next((v for v in groups[which] if v.name == request.args.get("video")),
                 groups[which][0] if groups[which] else None)
    return render_template("jumps.html", subject=subject, names=names, which=which, groups=groups, video=video,
                           ready=bool(video) and jumps.ready(study, subject, video.name),
                           cycle_name=paths.name(study), check=current, settings=study["jump"],
                           utc_offset_hours=study["source"]["utc_offset_hours"])


@app.route("/jumps/<subject>/<name>/prepare", methods=["POST"])
@only(roles.ADMIN)
def jumps_prepare(subject: str, name: str):
    """Read one jump from the study folder and keep it. Answers when done."""
    local, study, video = _jump(subject, name)
    if not Path(local["source_dir"]).is_dir():      # out of reach looks like "not there": say so, change nothing
        return jsonify(ok=False, error="The study folder cannot be reached. Nothing was changed. Connect and try again.")
    try:
        jumps.prepare(Path(local["source_dir"]), subject, video, study)
    except jumps.NotThere as problem:
        return jsonify(ok=False, error=str(problem))
    return jsonify(ok=True)


@app.route("/jumps/<subject>/<name>/status")
@only(roles.ADMIN)
def jumps_status(subject: str, name: str):
    """What is being read for this jump right now, for the line on the page."""
    return jsonify(jumps.progress(subject, name) or {})


def _kept(file: Path, mimetype: str, **more):
    """A file made for the jump page. It can be made again under the same
    name, so the browser is told to store nothing."""
    if not file.exists():
        abort(404)
    response = send_file(file, mimetype=mimetype, etag=False, max_age=0, **more)
    response.headers["Cache-Control"] = "no-store"
    response.headers.pop("Last-Modified", None)
    return response


@app.route("/jumps/<subject>/<name>.mp4")
@only(roles.ADMIN)
def jumps_video(subject: str, name: str):
    _, study, video = _jump(subject, name)
    return _kept(jumps.video_file(study, subject, video.name), "video/mp4", conditional=True)


@app.route("/jumps/<subject>/<name>/data")
@only(roles.ADMIN)
def jumps_data(subject: str, name: str):
    """The frame timestamps and the sensors' samples, as kept (gzip)."""
    _, study, video = _jump(subject, name)
    response = _kept(jumps.data_file(study, subject, video.name), "application/json")
    response.headers["Content-Encoding"] = "gzip"
    return response


@app.route("/fetch", methods=["GET", "POST"])
@only(roles.ANNOTATOR)
def fetch_page():
    """Download the participant's shared clips from the RDM, with progress.
    POST tries again after a failure."""
    local = config.load_local()
    if not _is_set_up(local) or clipset.state(local["subject"]) != "none":
        return redirect(url_for("home"))
    study, subject = config.load_study(), local["subject"]
    progress = transfer.snapshot("download", subject)
    if progress["state"] == "idle" or request.method == "POST":
        folder, subject_dir = share.root(local, study), Path(local["source_dir"]) / subject
        transfer.start("download", subject,
                       lambda report: share.unpack(folder, subject, subject_dir, study, report))
        if request.method == "POST":
            return redirect(url_for("fetch_page"))
        progress = transfer.snapshot("download", subject)
    return render_template("transfer.html", kind="download", subject=subject,
                           progress=progress, status_url=url_for("transfer_status", kind="download"))


@app.route("/upload/<subject>", methods=["GET", "POST"])
@only(roles.ADMIN)
def upload_page(subject: str):
    """POST puts this computer's clips on the RDM as a zip. GET shows how far
    it has got."""
    found, elsewhere = _participant(subject)
    if found is None:
        return elsewhere
    local, study, _ = found
    if clipset.state(subject) != "complete":
        return redirect(url_for("participant_page", subject=subject))
    if request.method == "POST":
        if _busy_elsewhere(subject):
            return _wait_your_turn(subject)
        folder = share.root(local, study)
        if share.standing(folder, subject, bool(local.get("clip_limit"))) == "upload":
            def upload(report):
                share.pack(folder, subject, report)
                participants.note_shared(subject)       # the admin's table shows it at once
            transfer.start("upload", subject, upload)
        return redirect(url_for("upload_page", subject=subject))
    progress = transfer.snapshot("upload", subject)
    if progress["state"] == "idle":
        return redirect(url_for("generate_page", subject=subject))
    return render_template("transfer.html", kind="upload", subject=subject, progress=progress,
                           status_url=url_for("transfer_status", kind="upload", subject=subject))


@app.route("/transfer/<kind>/status")
def transfer_status(kind: str):
    """An annotator's download is for the participant in local.toml; the
    admin's upload names its participant in the address."""
    subject = request.args.get("subject") or (config.load_local() or {}).get("subject")
    return jsonify(transfer.snapshot(kind, subject) if subject else {})


@app.route("/signin", methods=["GET", "POST"])
@only(roles.ANNOTATOR)
def signin_page():
    """Ask the rater's name once, when the clips are ready, and keep it in
    local.toml."""
    local = config.load_local()
    if (local is None or local.get("name")
            or clipset.state(local["subject"]) != "complete"):
        return redirect(url_for("home"))
    typed = request.form.get("name", "")
    verdict = _name_verdict(local, typed) if request.method == "POST" else None
    if verdict in ("free", "unchecked"):
        config.set_local("name", annotations.clean_name(typed))
        return redirect(url_for("home"))
    return render_template("signin.html", typed=typed, verdict=verdict)


def _name_verdict(local: dict, typed: str) -> str:
    """What to make of a rater's name: 'empty' (nothing usable in it), 'taken'
    (already has ratings on the RDM for this participant), 'free', or
    'unchecked' (the RDM could not be asked, so the name is let through)."""
    name = annotations.clean_name(typed)
    if not name:
        return "empty"
    try:
        folder = share.root(local, config.load_study())
        return "taken" if name in shared_ratings.taken_names(folder, local["subject"]) else "free"
    except share.Unreachable:
        return "unchecked"


@app.route("/signin/check")
def signin_check():
    """For the sign-in page, as a name is typed: is it free?"""
    local = config.load_local()
    typed = request.args.get("name", "")
    verdict = _name_verdict(local, typed) if _is_set_up(local) else "unchecked"
    return jsonify(verdict=verdict, name=annotations.clean_name(typed))


@app.route("/summary/<subject>")
@only(roles.ADMIN)
def summary_page(subject: str):
    """The data summary of a participant whose videos have been read. This
    page reads nothing itself: videos are read by the data check, for all
    participants together."""
    found, elsewhere = _participant(subject)
    if found is None:
        return elsewhere
    local, study, subject_dir = found
    recording = loader.cached(subject_dir)
    if recording is None:
        return _nothing_yet(subject)
    return render_template(
        "summary.html",
        subject=subject,
        summary=summary.build(recording.videos, study, recording.missing),
        read_at=recording.read_at,
        study=study,
        clip_state=clipset.state(subject),
        may_generate=_may_generate(study),
    )


@app.route("/summary/status")
def summary_status():
    return jsonify(loader.snapshot())


@app.route("/generate/<subject>", methods=["GET", "POST"])
@only(roles.ADMIN)
def generate_page(subject: str):
    """The participant's clips. POST starts cutting them and GET resumes an
    interrupted run, but only once the three steps before clip generation are
    done (parkour/cycle.py). Until then the page shows what exists and starts
    nothing."""
    found, elsewhere = _participant(subject)
    if found is None:
        return elsewhere
    local, study, subject_dir = found

    differences = clipset.design_differences(subject, study)
    if differences:
        return render_template(
            "mismatch.html", differences=differences, folder=clipset.folder(subject)
        )

    allowed = _may_generate(study)
    posted = request.method == "POST" and allowed
    state = clipset.state(subject)
    if state == "none" and not posted and extract.snapshot(subject)["state"] == "idle":
        return redirect(url_for("summary_page", subject=subject))    # nothing started yet
    if state != "complete" and allowed:
        if _busy_elsewhere(subject):
            return _wait_your_turn(subject)
        extract.ensure_running(subject, subject_dir, study)
    if posted:
        return redirect(url_for("generate_page", subject=subject))   # so a reload does not re-post
    # Once every clip is cut, the page also lists the clips and offers to go on.
    clips = clipset.read_segments(subject) if state == "complete" else []
    return render_template(
        "generate.html",
        subject=subject,
        study=study,
        source=subject_dir,
        folder=clipset.folder(subject),
        progress=extract.snapshot(subject),
        clip_limit=local.get("clip_limit"),
        locked=state != "complete" and not allowed,
        clips=clips,
        spacing=clipset.spacing(clips) if clips else None,
        # How the finished clips stand against the RDM: can they be uploaded?
        standing=share.standing(share.root(local, study), subject,
                                bool(local.get("clip_limit"))) if clips else None,
    )


@app.route("/generate/<subject>/status")
@only(roles.ADMIN)
def generate_status(subject: str):
    return jsonify(extract.snapshot(subject))


# ---- Annotation: one clip at a time, in the rater's own order ----

def _annotation():
    """What the annotation pages work with, or (None, where to go instead).

    Returns ((subject, rater, study, clips in the rater's order, labels so
    far), None) when the rater is signed in and every clip has been cut.
    """
    local = config.load_local()
    if local is None or not local.get("name"):
        return None, redirect(url_for("home"))
    subject, rater, study = local["subject"], local["name"], config.load_study()
    differences = clipset.design_differences(subject, study)
    if differences:
        return None, render_template(
            "mismatch.html", differences=differences, folder=clipset.folder(subject)
        )
    if clipset.state(subject) != "complete":
        return None, redirect(url_for("home"))
    ordered = annotations.order(clipset.read_segments(subject), rater)
    return (subject, rater, study, ordered, annotations.read(subject, rater)), None


@app.route("/annotate")
@app.route("/annotate/<int:position>")
@only(roles.ANNOTATOR)
def annotate_page(position: int | None = None):
    """Show a clip, with a set of labels for each arm.

    With no position, the first clip that still needs a label. A position
    shows that clip, to label it or to change a label; a rater can go back to
    any earlier clip, and forward only as far as the first unfinished one.
    Choosing labels saves nothing and does not move on. The rater confirms
    with Next, which saves both labels in one row (see annotate_confirm).
    """
    found, elsewhere = _annotation()
    if found is None:
        return elsewhere
    subject, rater, study, ordered, labels = found

    upcoming = annotations.next_position(ordered, labels)   # first clip not fully labelled
    if position is None:
        if upcoming is None:
            return redirect(url_for("done_page"))
        position = upcoming
    furthest = len(ordered) - 1 if upcoming is None else upcoming
    if not 0 <= position <= furthest:
        return redirect(url_for("annotate_page"))

    clip = ordered[position]
    last = position == len(ordered) - 1
    return render_template(
        "annotate.html",
        clip=clip,
        position=position,
        total=len(ordered),
        labelled=annotations.n_complete(ordered, labels),
        labels=study["labels"],
        arms=annotations.ARMS,
        arm_keys=annotations.ARM_KEYS,
        current=labels.get(clip.segment_id, {}),
        previous_url=url_for("annotate_page", position=position - 1) if position else "",
        next_url=url_for("done_page") if last else url_for("annotate_page", position=position + 1),
        clip_set=clipset.set_code(subject),
    )


@app.route("/annotate/confirm", methods=["POST"])
@only(roles.ANNOTATOR)
def annotate_confirm():
    """The rater has pressed Next: record the clip's two labels in its row,
    then show the next clip. If the labels are the ones already there,
    nothing is written."""
    found, elsewhere = _annotation()
    if found is None:
        return elsewhere
    subject, rater, study, ordered, labels = found
    by_key = {label["key"]: label["name"] for label in study["labels"]}
    segment_id = request.form.get("segment_id")
    keys = {arm: request.form.get(arm) for arm in annotations.ARMS}
    position = next((i for i, s in enumerate(ordered) if s.segment_id == segment_id), None)
    if position is None or any(key not in by_key for key in keys.values()):
        abort(400)
    both = {arm: by_key[key] for arm, key in keys.items()}
    if labels.get(segment_id) != both:
        annotations.save(subject, rater, segment_id, both)
    if position == len(ordered) - 1:
        return redirect(url_for("done_page"))
    return redirect(url_for("annotate_page", position=position + 1))


@app.route("/clips/<clip_set>/<segment_id>.mp4")
def clip_file(clip_set: str, segment_id: str):
    """One clip of the set now on disk.

    Clip numbers are reused every time clips are generated, so two things
    stop a browser from ever showing a clip from an earlier set: the address
    carries the code of the set, and the browser is told to store nothing.
    """
    subject = (config.load_local() or {}).get("subject")
    if (not subject
            or clip_set != clipset.set_code(subject)
            or segment_id not in {s.segment_id for s in clipset.read_segments(subject)}):
        abort(404)
    response = send_file(
        clipset.clip_path(subject, segment_id),
        mimetype="video/mp4", conditional=True, etag=False, max_age=0,
    )   # conditional: lets the player ask for part of the file, which looping needs
    response.headers["Cache-Control"] = "no-store"
    response.headers.pop("Last-Modified", None)
    response.headers.pop("Expires", None)
    return response


@app.route("/done")
@only(roles.ANNOTATOR)
def done_page():
    """Every clip has a label: show the counts and where the file is."""
    found, elsewhere = _annotation()
    if found is None:
        return elsewhere
    subject, rater, study, ordered, labels = found
    if annotations.next_position(ordered, labels) is not None:
        return redirect(url_for("annotate_page"))
    names = [label["name"] for label in study["labels"]]
    # Every clip is labelled. First the save: the file gets its dated name,
    # on this computer, at once. Then the same file goes to the RDM by
    # itself. The RDM is slow, so that runs in the background and this page
    # shows at once; it then asks done_outcome for the result.
    shared_ratings.save_finished(subject, rater)
    shared_ratings.start(share.root(config.load_local(), study), subject, rater)
    return render_template(
        "done.html",
        subject=subject,
        total=len(ordered),
        counts=annotations.counts(ordered, labels, names),
        arms=annotations.ARMS,
        file=annotations.current_path(subject, rater),
        last=len(ordered) - 1,
    )


@app.route("/done/outcome")
def done_outcome():
    """For the finished page: what the upload of the labels came to, as a
    piece of page. Empty, with status 202, while the upload is under way."""
    local = config.load_local()
    if not (local and local.get("name")):
        abort(404)
    uploaded = shared_ratings.outcome(local["subject"], local["name"])
    if uploaded is None:
        return "", 202
    return render_template(
        "_upload_outcome.html", uploaded=uploaded, rater=local["name"],
        ratings_folder=f"{config.load_study()['share']['folder']}/{share.RATINGS}",
    )


# ---- Annotation summary: how far the rater has got ----

@app.route("/annotations")
@only(roles.ANNOTATOR)
def annotation_summary():
    """Progress and label counts. Offers annotation only when it is available."""
    local = config.load_local()
    if local is None or not local.get("name"):
        return redirect(url_for("home"))
    subject, rater, study = local["subject"], local["name"], config.load_study()
    state = clipset.state(subject)
    ordered = [] if state == "none" else annotations.order(
        clipset.read_segments(subject), rater)
    labels = annotations.read(subject, rater)
    names = [label["name"] for label in study["labels"]]
    return render_template(
        "annotation_summary.html",
        subject=subject,
        total=len(ordered),
        labelled=annotations.n_complete(ordered, labels),
        ready=state == "complete" and not clipset.design_differences(subject, study),
        arms=annotations.ARMS,
        counts=annotations.counts(ordered, labels, names),
        where=shared_ratings.standing(subject, rater),
        ratings_folder=f"{study['share']['folder']}/{share.RATINGS}",
    )


# ---- Docs: how the method works and what to watch for ----

@app.route("/docs")
def docs_index():
    # The presentation is one ready-made file (slides.py makes it); link it if it is there.
    slides = "slides/data-problems.html"
    return render_template("docs/index.html", groups=docs.GROUPS,
                           slides=slides if (Path(app.static_folder) / slides).is_file() else None)


@app.route("/docs/<slug>")
def docs_page(slug: str):
    """One docs page. Pages that show measurements wait for the videos."""
    if (found := docs.find(slug)) is None:
        abort(404)
    page, previous, following = found
    study = config.load_study()
    values = dict(page=page, previous=previous, following=following,
                  group=docs.group_of(page), study=study,
                  **docs.settings(study), **docs.figures(study))
    if page.needs_videos:
        setup, elsewhere = _docs_participant(page)
        if setup is None:
            return elsewhere
        recording, waiting = _recording(setup)
        if recording is None:
            return waiting
        values.update(subject=setup[2].name,
                      report=timing_report.build(recording.videos, study))
    return render_template(page.template, **values)


def _docs_participant(page):
    """Whose measurements a docs page shows: (setup, None) or (None, where to
    go instead). An annotator's are those of the participant in local.toml.
    The admin's page names one in its address (?participant=Pxx); without
    one, the admin is asked to pick from those read on this computer."""
    local = config.load_local()
    if not roles.is_admin(local):
        setup = _setup()
        return setup, (None if setup else redirect(url_for("home")))
    if not local.get("source_dir"):
        return None, redirect(url_for("setup_page"))
    subject = request.args.get("participant")
    if subject:
        found, elsewhere = _participant(subject)
        if found and loader.cached(found[2]) is None:      # not read yet: the check reads videos
            return None, _nothing_yet(subject)
        return found, elsewhere
    try:
        rows, _ = participants.overview(Path(local["source_dir"]), share.root(local, config.load_study()))
    except share.Unreachable:
        return None, render_template("unreachable.html", folder=local["source_dir"])
    return None, render_template("docs/choose.html", page=page,
                                 read=[row for row in rows if row.usable and row.read_at])


if __name__ == "__main__":
    # `--dev`: restart on a change to the code, and reload the open page on a
    # change to any of the app's files. For development only.
    app.config["DEV"] = "--dev" in sys.argv
    # The port is 5000 unless PARKOUR_PORT says otherwise (run.bat passes it on).
    port = int(os.environ.get("PARKOUR_PORT", 5000))
    app.run(host="127.0.0.1", port=port, debug=app.config["DEV"])
