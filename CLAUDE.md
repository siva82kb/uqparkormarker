# UQ Parkour Annotator

Local Flask app for labelling random 1 s video windows with FAABOS categories.
See `README.md` for usage and `PLAN.md` for the design and open decisions.

## Code conventions

- Concise, well-commented, highly modular code. One job per module.
- Standard library first. Third-party packages are limited to Flask,
  imageio-ffmpeg and h5py. h5py is there for one job only: reading the
  APDM sensor files (HDF5) for the admin's jump page (`parkour/jumps.py`),
  and it is loaded only there. Do not use it, or the numpy it brings, for
  anything else.
- `app.py` holds routes only. Logic lives in the `parkour/` package.
- Storage is plain CSV for the clip list and the labels. No database.
  Small notes the app keeps for itself (the saved reading of the videos,
  time spent, what was uploaded) are JSON files in the subject's folder.
- The app never throws away anything a person or a cycle made. Only
  `reset.py`, run by hand, clears a subject of the earlier set, and it
  moves annotation files to `data4annotation/_archive/` instead of
  deleting them. A cycle's files leave only by being archived
  (`cycle_history._archive`): zipped into `cycle-archive/` in the
  cycles' folder, read back from the RDM and checked, and only then
  removed, here and on the RDM; and only for a cycle that is not
  current, or on returning to one, after the admin has confirmed. Clips are the one thing left out of the zip, on purpose
  (decided 2026-12-15): the clip list with frame numbers and timestamps
  is archived and the clips can be cut again from it. Never remove a file
  before its archive is known to be whole, and never overwrite an
  archive. A sync (`mirror.py`) never deletes anything.
- In `local.toml` the person's name is `name`, for both roles; `role`
  says what they do. Do not add a name key per role. (`rater` was the old
  key; `config.load_local` renames it once.)
- Two roles (`parkour/roles.py`): the admin prepares the data and never
  annotates; annotators only fetch clips, annotate and upload. The role is
  `role = "admin"` in `local.toml`, written by `admin.bat`. Every route for
  one role carries `@only(...)` in `app.py`; a new page must be given to
  one role or deliberately left open to both (Docs, status addresses).
- The admin's home page is the table of participants
  (`parkour/participants.py`). What the RDM said for it is saved in
  `data4annotation/participants.json` and asked again only with "Look
  again": asking takes most of a minute over the VPN.
- The admin has no one participant. Every admin page names its
  participant in its address (`/summary/Pxx`, `/generate/Pxx`,
  `/upload/Pxx`, docs pages with `?participant=Pxx`) and gets it through
  `_participant()` in `app.py`. Never read `subject` from `local.toml`
  on an admin page. `subject` is for annotators only, for now.
- The admin's pages for a participant show what has been made and start
  nothing by being opened. They never read videos (the data check does),
  and clips are cut only if `cycle.may_generate()` says so
  (`parkour/cycle.py`): the check, clean-up and approval must be done
  first, and the last two are not built, so generation is locked for now.
  Do not add a way round this.
- Two sets of material, never mixed. The *earlier set* (made before the
  four steps) lives in `data4annotation/<Pxx>/` and the `[share]` folder;
  it is what annotators label and it is never changed. What a *cycle*
  makes lives in the cycles' folder (`[cycle] folder` in `study.toml`,
  "Annotation-Parkour"), which has the same layout on this computer
  (`data4annotation/Annotation-Parkour/`) and on the RDM: `cycles.csv`,
  `cycle-archive/`, `cycles/<name>/{checks,readings,clips,ratings}`. Take
  every such path from `parkour/cycle_paths.py`; never from
  `clipset.folder`, and never write cycle material into the `[share]`
  folder. The admin's table shows the cycle; the earlier set is listed
  below it.
- The two copies of the cycles' folder are kept in step both ways by
  `mirror.sync` (through `cycle_history.sync`, which first sets aside a
  cycle folder that was archived elsewhere). Newer wins; nothing is
  deleted; clips, the history and the lock are left out. Anything that
  makes files for a cycle works on this computer's copy and then syncs.
- One admin works in the cycles' folder at a time: `admin_lock.py`,
  `_admin.lock` on the RDM, with the admin's name (`name` in
  `local.toml`, asked once). Anything that changes the cycles' folder must
  take it and give it back (`cycle_history._locked`, `check_job.start`).
  A lock is taken over only when abandoned and only on the admin's say.
- The current cycle is `[cycle] name` in `study.toml`. Changing it is
  noticed by `cycle_history.note()`, called through `_cycle_settled` in
  `app.py`, which every admin page that shows cycle material must call
  first. A new name starts a cycle. A name used before is returned to and
  ALWAYS starts afresh, after archiving what it held; the admin confirms
  first, as a guard against a slip, but there is no choice to keep old
  results. Every change and every archiving is a row in `cycles.csv`
  (admin, computer, zip). Admin pages that show cycle material name the
  cycle.
- The jump page (`/jumps/<Pxx>`, admin, `parkour/jumps.py`, on the
  `jump-sync` branch) plays a jump video with one sensor's data under it;
  the middle of the plot is the timestamp of the frame on screen. It offers
  only participants the current check has finished, and the jumps are the
  tasks named under `[jump]` in `study.toml` (left out of the design check).
  It shows times exactly as recorded: a frame's own timestamp and a
  sample's own time. Never shift or correct either on this page; an offset
  seen there is the thing to be measured. Opening the page reads nothing
  from the RDM. A jump is read once, when first asked for (a minute or two
  over the VPN), and kept in `cycles/<name>/jumps/<Pxx>/` on this computer
  as an `.mp4` and a `.json.gz`. These are copies that can be made again:
  making them takes no admin lock and starts no sync; a later sync carries
  the `.json.gz` to the RDM and leaves the `.mp4` out, as it does clips.
- The title bar links only to Participants (admin), Annotation summary
  (annotators) and Docs.
  Steps of normal use (generating, annotating) get no link there; pages
  offer them as buttons when they are available. Anything that explains
  the method or its problems is a docs page, listed in `parkour/docs.py`.
- The website is beautiful, minimal, professional and clean: plain HTML, one 
  stylesheet, one script, no front-end framework.

## Sharing through the RDM (temporary, for ICORR)

The design is in `PLAN.md` under "ICORR (temporary)". Points that are easy to
get wrong:

- The share folder name is `[share] folder` in `study.toml`. It is left out
  of the design check (`clipset.NOT_DESIGN`), so changing it never makes
  clips count as mismatched.
- Two different codes: `clipset.set_id` is the same wherever the same clips
  are, and is what tells shared clips from other clips. `clipset.set_code`
  changes on every generation and only keeps browsers from showing old clips.
- A missing file on a drive that is out of reach looks like a file that is
  not there. Always check the study folder first (`share.need_study_folder`)
  and treat failure as "not reachable": say so, change nothing, try later.
- The rater a set of ratings belongs to is decided by `uploaded_as` in
  `local.toml`, so a rater is tied to one computer. That is intended.
- Label files never go in the clips zip, and uploaded ratings are never
  replaced or deleted.

## Lessons from bugs

- **Never let a browser keep a clip.** On 2026-11-19 clips were served with
  a one-hour cache under addresses that are reused when clips are generated
  again (`seg_0001.mp4` ...). After regenerating, the browser showed the old
  videos, and labels were saved against the wrong clips. Clip addresses now
  carry a code for the set and are served `no-store`. Keep both. The same
  applies to anything else whose name is reused for new content.
- **Test a setting on a fresh start as well as on a resumed one.** The
  `clip_limit` test setting worked when the clip list already existed and
  was ignored the first time a list was made.

## Documentation

- The `.md` files must never be out of sync with the code. Any change to
  behaviour, folder layout, settings or build status updates `PLAN.md`,
  `README.md`, the docs pages in the app and this file in the same piece of work.
- The docs pages in the app (`templates/docs/`, listed in
  `parkour/docs.py`) are the only explanation of the method, for people
  who will interpret the results. Keep one copy: do not add a text
  version elsewhere. Write them in short, plain sentences with worked
  examples; the user finds dense technical wording hard to follow.
- Docs pages never write out a value that `study.toml` sets (number of
  clips, clip length, gap limit). They print what `docs.settings()` gives.
- Use one word per thing: a *video* is a recorded file, a *clip* is a
  one-second piece of it. Do not also call a clip a window or a segment in
  explanations.
- Never write participant names, the RDM path or the RDM record name in any
  committed file. Use `Pxx` and `<source>`.

## Parked problems

### Frame timestamps can be late (found 2026-11-19, worked around, not fixed)

The clips are to be lined up with the sensor data later, so this matters.
Do not implement a fix without the user's agreement on the method.

**Decided for now (quickest fix, for the ICORR paper).** Use one
participant, the one least affected. Never sample a window that contains a
repeated stamp or a step over 0.1 s (`parkour/timing.py`,
`max_step_seconds` in `study.toml`). Nothing is corrected. A proper fix and
the sync to the sensors remain to be done.

- **Cause.** In the recorder (github.com/siva82kb/armusevideo), the camera
  thread stores the read time in one shared variable (`imgtime`) and the
  main thread writes whatever that variable holds when it gets to a frame.
  When the main thread is busy, frames queue up and are then written in a
  burst with the current time, not their own. A stamp is therefore never
  early, but can be seconds late. Repeated stamps are a by-product.
  The repository writes video at 10 fps; the study recordings are 30 fps,
  so they were made with a modified version whose stamping logic has not
  been confirmed to be the same.
- **Size, across the six participants whose videos sit directly in
  `Video/`.** Frames stamped more than 0.2 s late: 0.03% in the cleanest
  participant, 2 to 3.3% in the other five. Worst single lag: 0.55 s in the
  cleanest, 2 to 11 s in the others. Separately, every session has time
  with no frames at all (0.6 to 17.7 s per session of 48 to 76 min), so
  counting frames at 30 fps cannot replace the stamps over long stretches.
  All six have a `.vidt` for every video and matching frame counts.
- **What mostly works.** A 1 s window with no repeated stamp and no step
  over 0.1 s is nearly always well-timed. The worst such window is 76 to
  128 ms late in five participants and 211 ms in one. The rule keeps 88 to
  97.5% of windows (76 to 95% of task video) and leaves 1 to 8 of the 91
  tasks with no usable window.
- **Missing frames are a separate problem (found 2026-11-19, not acted
  on).** The "time with no frames" above is frames the camera did not
  deliver, not late stamps: steps longer than 1/30 s with no catch-up
  after them. In the cleanest participant the session is 5.2 s short of
  frames: 1.4 s at the 200 changes of video file, and 3.8 s in one 15 s
  unlabelled video where the camera ran at about 20 fps. Elsewhere the
  camera's rate is 30.00 fps. The timestamp rule does not catch this, so
  0.28% of allowed windows (352 of 127,273) span more than 1 s by their
  own stamps, the longest 1.96 s; such a clip plays faster than life.
  Not measured for the other five participants. A possible rule: also
  limit the time from a window's first stamp to its last. Not agreed.
- **Jump recordings.** Used for syncing (see below). In most participants
  one or both jump recordings contain one to three repeated stamps or
  pauses, so they are not automatically clean.
- **Frame rate matters.** Recordings from 2022 made at 10 fps show almost
  no repeated stamps and no pauses; one made at 30 fps shows repeats but no
  long lags. So 30 fps explains the scattered repeats, and the multi-second
  lags in the study recordings need some further cause that varies by
  session.
- **Options discussed.** (a) Drop windows with a repeated stamp or a
  pause: chosen for now. (b) Estimate capture times: a frame was read no
  later than its own stamp, and no later than any later frame's stamp minus
  the frames between. (c) Both: correct, and record each clip's lag.
- **Not addressed by any of these.** One-frame jitter (about 30 ms), and
  the fixed delay between capture and stamp.
- **Syncing to the sensors.** A jump task at the start and end of each
  session is meant for this. Landings seen in both video and sensor data
  give the offset and drift between the video computer's clock and each
  sensor clock, and cancel the fixed camera delay. Whether the jumps are
  essential or only a check depends on whether the sensors share the
  computer's clock, which is not yet known. The app's job is only to hand
  over clips with exact frame numbers and well-timed stamps.
- **Current state of the code.** Windows failing the rule above are not
  sampled. Task video and unlabelled video are sampled separately
  (`task_share` in `study.toml`), and within each every allowed window start
  is equally likely. `start_time` and
  `end_time` in `segments.csv` are raw stamps of the first and last frame.
  The share of windows left out is shown on the summary page.
- **Two readings of repeats at the start of a video (found 2026-12-15;
  settled for one video only).** In the cleanest participant, the latest stamp of the session
  is frame 0 of the first video: 57 frames whose stamps span 1.32 s, 18 of
  them repeats, then a steady 30 fps. The file was named 0.51 s before the
  first stamp. Either frames had waited (the stamps are about 0.5 s late,
  as `lag.py` and the evidence page assume) or frames were saved twice (no
  stamp is late, 18 pictures are duplicates). The stamps cannot tell these
  apart. Comparing the pictures in the `.avi` does. Done by hand on
  2026-12-15 for the first 40 frames of that video: the 12 frames with a
  repeated stamp take as many bytes in the file as their neighbours and
  have as many changed pixels, so they are different pictures. There the
  frames were waiting and the stamps are late. Do not state this for other
  videos or participants until the data check has looked at them.
- **Clip generation is the last and costly step** (said 2026-12-15): done
  once, for all participants, only after every participant has been
  through steps 1 to 3. Annotators will then be pointed at the cycle whose
  clips they label, and their ratings go in that cycle's folder.
- **The four steps (agreed 2026-12-15; not built).** Complete check,
  clean-up, admin approval, clip generation: strictly in that order, and
  always for all participants together, never one alone. Only the most
  recent complete check counts. A participant added later gets the most
  recent complete cycle applied. The admin approves and the name is
  logged. What a cycle makes goes in the cycles' folder; never change,
  move or delete what was made before. Clean-up is not defined yet: do not build it, or anything that
  depends on what it is, before the user says what it covers. `PLAN.md`
  section 11.
- **Roles and the data check (agreed 2026-12-15; roles built, check not).** `PLAN.md`
  section 11. An admin checks the data, then makes and shares clips;
  annotators only annotate. A check is always all participants under one
  set of rules, from one Check button, kept in a dated folder under
  `cycles/<name>/checks/` in the cycles' folder. Never offer a check of one participant
  alone. Do not start the long run on the RDM until the user says so.
- **The current check and its summaries.** The current check is the most
  recent one started in the cycle. Admin pages that show check results
  name it by its date-time ID. Each participant it has finished has a
  detailed summary page (`<Pxx>/videos.html` in the check's folder,
  written by the check, or made on first request from the cycle's
  reading: `check_job.details`). Offer only the current check's
  summaries in the app, never an earlier check's. Each summary page
  says at its top which cycle and check it belongs to, and the rules.
- **Steps 2 to 4 belong to a check ID** (agreed 2026-12-15). When
  clean-up, approval and clip generation are built, each must record the
  ID of the check it was made against, refuse to run if the steps before
  it belong to another check, and name the ID on its pages. A new check
  resets the later steps. `PLAN.md` section 11, `parkour/cycle.py`.
- **Report on a subject's videos.** `report.py`, run by hand, writes
  `data4annotation/<subject>/report/videos.csv` and `videos.html`
  (`parkour/video_report.py`, `video_report_page.py`): for each video, the
  end of the video before it, the time in the file name, the first stamp,
  the surplus of frames at the start, and the frame rate by the stamps.
  Measured values only.
- **Presentation.** `slides.py`, run by hand, makes Quarto slides on the
  problems in the data: `presentation/data-problems.qmd` rendered to
  `static/slides/data-problems.html`, linked from the Docs page. The
  `.qmd` holds wording only. Never type a number or a participant into it:
  add the number to `parkour/slides.py` and write `{{< var name >}}`
  (`tests/test_slides.py` checks both). Three slides are one lean picture
  each of one problem (`parkour/slide_figures.py`): a gap and catch-up, a
  surplus at the start, missing frames. All three plot the same thing,
  how far the clock has run ahead of the frame count, so their shapes can
  be compared. The upright axis is labelled with the formula itself,
  `(t_i - t_0) - (i - i_0) / rate`, and the symbols are defined under the
  picture; do not replace it with a phrase (the user's choice,
  2026-12-15). The gap example is the clearest one among all participants
  the cycle's check has read, so it may be another participant's; its
  name reaches the slide through a variable. The slides show findings and point
  to the docs pages; they do not explain the method again. They use the
  website's colours and its heading font (`presentation/slides.scss`
  follows `static/style.css`), but their text is in Nunito, not the
  website's Roboto (the user's choice, 2026-12-15). The fonts are put
  inside the page from `static/fonts`. The pictures use Nunito too: a picture shown as an image cannot use the page's fonts, so `slides.in_slide_font` puts the font inside each one.
  The missing-frames picture has a second panel under it: the frame rate by
  the timestamps over a window of one second's frames
  (`slide_figures.running_rate`).
  Two more slides sum up every participant the cycle's check has read
  (`parkour/overall_figures.py`): repeated timestamps in each minute of
  video, and the frame rate over each second. Each has a histogram of all
  together, a thin curve for each participant and a thick curve for all (kernel
  density estimates, written in the standard library), and says under it
  which participants, cycle and check it is from. These two go into the page
  itself (`presentation/_overall_*.md`, raw HTML), not in as images, so
  that pointing at a curve or a name highlights it and shows its numbers;
  the rules for that are a `<style>` inside the picture, with no script.
  One slide sets out sampling clips to estimate a detector's FPR and FNR;
  its rough planning numbers (expected rates, margin) are constants in
  `parkour/slides.py` (`PLAN_*`, `sampling()`), first guesses only.
  Another shows the jump page and the plan for checking drift against an
  ankle sensor; its picture, `presentation/figures/jump_page.png`, is a
  screenshot taken by hand and shows people, and the drift allowed is
  `DRIFT_LIMIT_MS` in `parkour/slides.py`.
  Whether the
  generated files, which hold one participant's numbers, may be committed
  is not decided: ask before committing them.
- **Docs pages.** Four pages under `/docs` (`timing-problem`,
  `timing-evidence`, `timing-rule`, `timing-open`) explain the problem, show
  it in the loaded subject's stamps, and set out the rule with its pros,
  cons and the alternatives (`PLAN.md` section 3a). `lag.py` measures
  lateness for these pages only (option (b)'s limit, used as a
  measurement, never to correct). The survey figures on the rule page are
  fixed text; update them if the survey is redone.

## Environment

- Run everything through `uv` (`uv run python ...`), never Anaconda, so
  development matches what raters get. Python 3.12, pinned in `pyproject.toml`.
- Raters start the app by double-clicking `run.bat`. It downloads uv, Python
  and the packages into `.runtime/` (git-ignored) on first start, and
  nothing is installed elsewhere. It must keep Windows line endings
  (`.gitattributes`). `PARKOUR_PORT` changes the port, for testing a second
  copy beside the first.
- One copy of the app runs at a time, on one port. Before starting,
  `run.bat` asks the port which copy is there (`run_check.ps1`, the
  `/whoami` address, `parkour/instance.py`): the same folder opens the
  browser; another folder is closed only if the person says yes; a program
  that is not the app is never closed. Do not make `run.bat` pick another
  port by itself.
- Tests: `uv run python -m unittest discover -s tests -t .`
- `uv run python app.py --dev` reloads the open page when any app file is
  saved (`parkour/devreload.py`). Development only; raters run without it.
- Source videos are on the RDM, mapped as a drive on this machine. The folder
  and subject in use are in `local.toml` (not committed).
- The RDM is slow over the VPN: one to two seconds to open any file. Do not
  scan it recursively; list one folder at a time and read files in parallel.
- Anything slow to produce for a subject is produced once and saved under
  `data4annotation/<subject>/` with the time it was made, then reused. It
  is redone only when the user asks. The timestamps read from the videos
  are saved this way (`parkour/recording_store.py`).
- `data/221125_SK_Test` is an early test recording with an older layout
  (`videos/` subfolder, 10 fps). The app no longer reads it.
- `private/` holds the user's older analysis code and data. Read-only reference.
