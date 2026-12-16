# UQ Parkour Annotator: build plan

Status: build in progress. See section 9 for what is done.

## ICORR (temporary)

This section is temporary. It describes what is being built now so that the
annotation for the ICORR paper can be done. A final version of the way
clips are shared and handled will be designed after brainstorming with the
group, and will replace this section.

Where this section and the rest of the plan disagree, this section is what
applies to the ICORR work.

### What the ICORR work uses

- **One participant**, the one whose timestamps are least affected by the
  late-timestamp problem (see `CLAUDE.md`, "Parked problems").
- **The current settings in `study.toml`**: 1 s clips, the timestamp rule,
  and 70% of clips from task video. The number of clips is set low while
  the app is being tested and will be raised for the real set.
- **Raters are investigators on the study.** Most are clinicians, so the
  app must do the work: nothing is to be done by hand.

### The shared folder on the RDM

Clips are generated once, by one person, and every rater labels the same
files. Clips and ratings are shared through one folder on the RDM, inside
the study folder:

```
<source>/ICORR27 Annotate/
    clips/
        <Pxx>/
            <Pxx>_clips.zip        everything a rater needs, in one file
            <Pxx>_clips_id.txt     a short code that identifies the set
    ratings/
        <Pxx>_<rater>_annotations_<YYYYMMDD-HHMMSS>.csv
```

- The folder has a name of its own because the procedure for cutting clips
  will change. Clips made by a later procedure go in a folder with a
  different name, so the two are never mixed. The name is the setting
  `folder` under `[share]` in `study.toml`. That setting is not part of the
  design that clips are checked against, so changing it does not make
  existing clips count as mismatched.
- **The zip** holds the clips, `segments.csv`, `design.toml` and the saved
  reading of the videos (`recording.json.gz`). No label file ever goes in
  it. It is written under a temporary name and renamed when complete, on
  upload and on download, so a half-copied zip is never taken for a whole
  one.
- **The set code** is made from `segments.csv` and `design.toml`. It lets
  the app tell, without downloading the zip, whether the clips on a
  computer are the shared ones.

### What the app does on start

For an annotator it checks in this order:

1. **No setup yet?** Ask where the study folder is (below).
2. **Are the clips on this computer?** Go to the annotator: the rater's
   name, then labelling.
3. **If not, is there a zip for the participant on the RDM?** Download and
   unpack it, with a progress bar, then go to the annotator.
4. **If neither**, say that nothing is ready to annotate yet.

For the admin: no setup yet, ask for the study folder; then always the
table of participants (section 11). Opening a participant there goes to its
data summary, which offers to generate clips, or to its clips page, which
offers to upload them.

If the study folder cannot be reached (VPN off, drive not mapped), the app
says so and asks the person to connect and reload. It never guesses.

### First-time setup

One page, in place of typing into `local.toml`:

- It asks for the study folder (the RDM drive, or a copy) and checks that it
  exists. It gives short instructions for connecting; these do not contain
  the RDM address, which is never written in a committed file.
- **Participant.** If the shared folder holds clips for exactly one
  participant, the app takes that one. If it holds several, the person
  picks from them. If it holds none, an annotator is told nothing is ready
  and nothing is saved. The admin is not asked for a participant at setup.

### Uploading clips

- When clips have been generated on a computer and the RDM has no zip for
  that participant, the generate page shows an **"Upload to RDM"** button.
- Pressing it packs the zip straight onto the RDM, with a progress bar.
- If a zip for the participant already exists, local clips are never
  uploaded: the button is not shown, and the upload checks once more just
  before writing.
- The button is not offered while the `clip_limit` test setting is on,
  since that would share only part of a set.

### Downloading clips

- The settings inside the zip must equal the rater's `study.toml` (apart
  from `[share]`). This is checked before the download. If they differ,
  the app says what differs and does not download.
- After unpacking, the saved reading of the videos is pointed at the
  rater's own study folder, so the data summary opens without reading the
  videos again, whatever drive letter the rater uses.

### Rater names

- **While typing**, the sign-in page says under the box whether the name is
  free. A name is taken if `ratings/` already has a file from it for this
  participant. While it is taken, the Start button is off. There is no
  pop-up. If the RDM cannot be reached, the page says the name could not be
  checked and lets the rater go on.
- **At the first upload** of ratings from a computer, the name is checked
  again. If it clashes, the app adds a random three-digit number (`ann`
  becomes `ann_417`) and tells the rater the name their ratings were
  uploaded under.
- The name used for uploads is remembered in `local.toml` as `uploaded_as`.
  Later uploads from the same computer use it without checking and count as
  the same rater. So **a rater must stay on one computer.**

### Uploading ratings

- When a rater has labelled every clip, the app copies their label file to
  `ratings/` by itself. Nothing is pressed.
- The annotation summary shows where the labels are in both places: the
  file on this computer (the undated one while work is in progress, else the
  newest dated one), and the same dated name on the RDM, or "Not uploaded
  yet". It says when there are changes that have not been saved. This is
  read from the files and the note on the computer, so the page does not go
  to the RDM for it.
- **The finished page never waits for the RDM.** Pressing Next on the last
  clip shows the finished page at once, with the labels table. The upload
  runs in the background; the page says "Uploading your labels to the RDM…"
  with a pulsing dot, and puts the result in its place when it is in. The
  labels are already saved on the rater's computer by then, so the rater
  need not wait.
- **The file has the same name on the rater's computer and on the RDM**,
  and the same contents: `<Pxx>_<name>_annotations_<YYYYMMDD-HHMMSS>.csv`.
  It is the dated file made by the save (section 6). The date and time are
  when the rater finished, not when the copy reached the RDM. Inside it,
  the `rater` column carries the name in the file name.
- An upload never replaces an earlier one. **The most recent file for a
  rater is the one that counts.** When an earlier one exists, the page says
  so, with its date, and that the new one is now the most recent.
- If nothing has changed since the last save, nothing is saved or uploaded
  again.
- If a rater changes a label after finishing, the next visit to the
  finished page saves a new dated file and uploads it. Each file is
  complete by itself, with one row per clip.
- If the rater's name gets a number at the first upload because of a clash,
  the files already saved on that computer are renamed to match, so the
  names stay the same in both places.
- A small note on the computer, `ratings_uploaded.json`, lists the dated
  files that have reached the RDM, so each is uploaded once.
- **Ratings are held back**, and the page says why, in two cases: the RDM
  has no zip for the participant yet (the clips must be shared first), or
  the clips on this computer are not the shared set (the person should run
  a reset and get the shared clips).

### When the RDM cannot be reached

The same rule everywhere (downloading clips, uploading clips, uploading
ratings, checking a name): the app says so in plain words, changes nothing,
and tries again the next time the page is opened. Ratings that could not be
uploaded stay safe on the rater's computer.

### Left out on purpose

- Any rule that a new set of clips must avoid footage used by an earlier
  set. The unique folder name keeps sets apart instead.
- A marker to stop two raters starting with the same name at the same
  moment. The three-digit number at upload covers it.

### Not settled

- Ethics approval probably does not cover copies of the clips on raters'
  own computers. This is set aside for now, because the raters are all
  investigators on the study. It must be settled before anyone else rates.
- The late timestamps, and lining clips up with the sensor data, are
  parked (see `CLAUDE.md`).
## 1. User flow

**Roles (built 2026-12-15, step 1 of section 11).** The pages below are now
split between two roles (`parkour/roles.py`, the `only` guard in `app.py`).
The admin has the table of participants (the admin's home page), the data
summary, generating and uploading clips. An annotator has the setup without that
choice, fetching clips, sign-in, annotation and the annotation summary. A
page of the other role sends the person to the home page. An annotator for
whom no clips are shared sees "Nothing is ready to annotate yet"
(`templates/not_ready.html`) and nothing is saved. Where the text below
says "the rater" for reading videos or generating, read "the admin".

### One-time setup

The first time the app runs on a machine, it asks where the data is and
writes the answers to `local.toml`. It does not ask again.

The order of the whole flow is fixed:

1. Where is the data? (this setup)
2. Read it and show the summary.
3. Click to generate the clips.
4. Only then the annotator part: the rater's name, then labelling.

The rater's name is never asked before the clips are ready.

For the ICORR work the setup is one page that asks for the study folder and
settles the participant (see "First-time setup" in the ICORR section). The
fuller sequence in the table below is the original design and has not been
built; it will be revisited with the rest of the sharing design.

| Step | Screen | What happens |
|---|---|---|
| 1 | Data source | "Do you have the source videos, or ready-made 1 s clips?" |
| 2a | Source folder (source videos only) | Shows short instructions for mapping the RDM drive in Windows. User pastes the folder path, which can be the mapped RDM drive or a local copy. The app checks it exists. |
| 2b | (ready-made clips) | No path is asked for. |
| 3 | Choose subject | Lists subjects from the source folder (route a) or from `data4annotation/` (route b). From the source folder, only folders named `P` plus digits whose videos sit directly in `Video/` are listed. Subjects that already have clips are marked "clips ready". |

`local.toml` then holds the data source, the source folder (route a only)
and the subject. The rater's name is added later, at sign-in (see "Every
start"). One rater per computer. To change the setup,
edit or delete `local.toml` by hand; there is no reset link for now.

### Every start

After setup, the app checks the subject's folder in `data4annotation/` and
opens on the matching page:

| State of the clips | Page shown |
|---|---|
| Settings mismatch | Mismatch message in place of generating and annotating. The data summary, the annotation summary (without its button) and the docs can still be opened. |
| None generated | Summary (section 3) with a button to start generating, then progress. Source-video route only. |
| Partly generated | Progress page. Generation resumes automatically from the first missing clip. |
| Complete, no rater name yet | Sign in: the rater types their name, once. It is cleaned into a file-safe form and saved in `local.toml`. |
| Complete | Annotation, at the rater's next unlabelled clip. |
| Complete and all labelled | Done: label counts and the path of the annotation file. |

The same page opens when the app's name in the title bar is clicked. The
title bar itself links only to the two summaries and the docs (section 3a).

**Settings mismatch.** Each clip folder holds `design.toml`, a copy of the
settings it was made with. If it differs from the current `study.toml` in any
way (sampling settings, clip settings or labels), the app stops. The message
lists the settings that differ and says to run `reset.py` (below), which
clears the old clips and sets any annotation files aside. The app never
deletes or overwrites clips itself.

**Folder names.** Clips are matched to source videos by subject folder name.
A renamed clip folder is treated as no clips.

A rater who chose the source-video route but already has complete clips for
the subject goes straight to annotation; nothing is regenerated.

Output for a subject, shared by all raters:

```
data4annotation/<subject>/
    recording.json.gz                   what was read from the source videos, and when
    segments.csv                        the sampled windows
    design.toml                         copy of the settings and seed used
    clips/seg_0001.mp4 ...
    generation_time.json                time spent generating so far, over every run
    <subject>_<rater>_annotations.csv   a rater's labels in progress (no date)
    <subject>_<rater>_annotations_<date>-<time>.csv   saved labels; same name on the RDM
    ratings_uploaded.json               what was last uploaded to the shared folder
```

A label file left from an earlier layout is renamed with `_older_layout_`
and a date in its name (section 6), and stays in the folder.

If this folder is copied to a rater's machine with the clips already in it,
that rater needs no access to the source videos.

### Starting afresh

`reset.py` clears a subject so that clips can be generated and labelled
again, for example after the software or `study.toml` has changed. It is
run by hand, with the app stopped: `uv run python reset.py`.

| File in `data4annotation/<subject>/` | What a reset does |
|---|---|
| `clips/`, `segments.csv`, `design.toml`, `generation_time.json`, `ratings_uploaded.json` | Deleted. They can be made again. |
| Every annotation file, in progress or dated | Never deleted. Moved to `data4annotation/_archive/<subject>_<date>-<time>/`. |
| `recording.json.gz` | Kept, unless `--recording` is given. |

The person's name in `local.toml` (`name`) is kept unless `--rater` is given;
`--rater` also removes the name used for uploads (`uploaded_as`). The
program lists what it will do and asks for the subject's name to be typed
before doing it (`--yes` skips the question). A subject other than the one
in `local.toml` can be named: `uv run python reset.py Pxx`. With
`--ratings` only the labels are cleared: the annotation files are moved to
the archive and the clips, `segments.csv` and `design.toml` are kept, so
the same clips can be labelled again. The app itself still never deletes
clips or labels.

### A report on a subject's videos

`report.py` is run by hand: `uv run python report.py` (or `... report.py Pxx`).
It is the first of the programs that look for problems in the data, made for
a presentation on those problems. It writes, from the saved reading of the
timestamps, to `data4annotation/<subject>/report/`:

- `videos.csv`: one row for each video (`parkour/video_report.py` lists the
  columns).
- `videos.html`: a page that opens by itself, with the same table, a plot of
  the wait before the first frame against the surplus at the start, and for
  each video the frame rate by the timestamps: over the last 15 frames
  (drawn from frame 15, where the window is first full) and from frame 0 up
  to each frame.

For each video three times are lined up: the last timestamp of the video
before it, the time in this video's file name, and the timestamp of its
first frame. The *surplus at the start* is the time the first 90 frames take
to film at the nominal rate, minus the time their timestamps span. A
positive surplus means frames were saved faster than the camera films.

Only measured values. Nothing is corrected, and the report has no effect on
which clips are chosen. Still to do: the same for the other subjects, a
report across subjects, and checks beyond timestamps.

### The presentation (started)

Slides on the problems in the data, for the study group. Made with Quarto
(revealjs) into one HTML file that holds everything it needs.

```
presentation/data-problems.qmd    the slides: wording only, no numbers
presentation/slides.scss          colours and heading font as the app; the text is in Nunito
presentation/_quarto.yml          Quarto settings
presentation/_variables.yml       written by slides.py: every number, by name
presentation/_stamps.md           written by slides.py: a table of timestamps
presentation/_fonts.html          written by slides.py: the website's fonts (static/fonts), held in the page
presentation/_overall_*.md        written by slides.py: two pictures of all participants together (parkour/overall_figures.py), put into the page itself so that pointing at a curve highlights it
presentation/figures/             written by slides.py: the plots. Three are one lean picture each of one problem, from real timestamps (parkour/slide_figures.py): a gap and catch-up, a surplus at the start, missing frames
static/slides/data-problems.html  the finished slides; the Docs page links to it if it is there
```

`uv run python slides.py` works out the report, writes the three generated
parts, runs Quarto and copies the result into `static/slides/`
(`parkour/slides.py` holds the logic). A number appears in the slides as
`{{< var name >}}`, never typed; a test checks that every name the slides
use is supplied and that the slides name no participant. Quarto is needed
only on the computer that makes the slides.

The slides show findings and point to the Docs pages for the method; they
do not explain the method a second time.

Not decided: whether the generated parts and the finished file, which hold
one participant's numbers and video file names, are committed (decision K
says participant data is never committed). Until that is decided they are
not committed. Also to do: copy the finished file to the shared folder.

Found with it in the one subject reported so far: only the first video of
the session has a surplus at its start (about 0.5 s, with a wait of about
0.5 s between the file being named and the first frame). At the other 200
changes of video the wait is a few hundredths of a second and there is no
surplus. Whether the surplus is frames that waited (late timestamps) or
frames saved twice (no lateness) cannot be told from the timestamps; the
pictures have to be compared.

That comparison was done by hand on 2026-12-15 for the start of that one
video. For each of its first 40 frames, the bytes the frame takes in the
`.avi` and the share of pixels unchanged from the frame before were
measured. The 12 frames with a repeated timestamp look like their
neighbours (about 27,000 bytes and about 61% of pixels unchanged while the
scene is still), so they are separately filmed pictures, not copies. For
this video the frames were waiting and the first timestamps are late. Not
checked: the other repeats of this subject, and the other subjects. The
data check (section 11) is to do this for every repeat.

## 2. Source data (as found on the RDM)

The source folder holds one folder per participant, named `P` plus digits,
among other folders that the app ignores.

```
<source>/Pxx/Video/experiment_details.json    subject name, task list, file-to-task mapping
<source>/Pxx/Video/{task_NNN|unlabelled_x}_<unix-microseconds>.avi
<source>/Pxx/Video/<same name>.vidt           one timestamp per frame
```

- `.vidt`: 8 bytes per frame, temporenc format, microsecond precision, local
  Brisbane time (UTC+10).
- The `.avi` header gives a nominal 30 frames per second. The measured rate
  differs from file to file (24 to 32 fps in one participant), so frame times
  always come from the `.vidt` file.
- A participant has about 180 to 200 videos, half task and half unlabelled.
- **Session subfolders.** Some participants have their videos in one or two
  session subfolders under `Video/` instead of directly in it. For now these
  participants are not offered in the subject list (see decision X).
- **Slow drive.** Over the VPN, opening any file on the RDM takes one to two
  seconds. The app therefore lists a folder once and reads 32 files at a
  time. Reading one participant takes one to two minutes; the page shows a
  progress bar meanwhile.
- **Read once.** What was read (every video's task, frame count, frame rate
  and timestamps) is saved in `data4annotation/<subject>/recording.json.gz`
  with the time of reading and the source folder. Every later start of the
  app uses that file and does not touch the source videos until clips are
  cut. The file is ignored if it is damaged or was read from a different
  folder. The data summary says when the videos were read. The file is
  replaced only by a new data check with "Read everything again" ticked
  (section 11); the summary page itself reads nothing.

The early test recording in `data/221125_SK_Test` has an older layout
(a `videos/` subfolder, 10 fps) and is no longer read by the app.

## 3. Data summary report

- Number of videos, split into task and unlabelled
- Total recorded time, and time per group
- Recording start and end, and overall span
- Frame rate: median, minimum, maximum
- Gaps between consecutive files longer than 1 s
- Problems: videos listed in `experiment_details.json` but absent, video
  without `.vidt`, frame count different from timestamp count, timestamps
  going backwards, filename time more than 1 s from the first frame.
- The share of possible windows left out of sampling by the timestamp rule
  (section 4), and how many tasks are left with no usable window.
- The first time, while the videos are being read, the page shows a
  progress bar and the video being read, then reloads into the summary.
  After that the summary opens at once from the saved read (section 2),
  and says when the videos were read.
- Task table: task number, name, duration, number of repeats
- A timeline strip showing task, unlabelled and gap periods
- Number of 1 s windows available for sampling: those that pass the
  timestamp rule and fit without overlapping

## 3a. Title bar, annotation summary and docs

**Which participant a page is about.** The admin has no one participant.
Each of the admin's pages names its participant in its address, so the
admin moves between participants freely and `local.toml` holds no
participant for the admin. An annotator still works on one participant,
named by `subject` in `local.toml`; that will change with the decision on
who labels which participants (section 10, "Still open").

Addresses of pages. Admin: `/participants`, `/participants/<Pxx>` (where
"View" leads: the clips if some exist, else the summary),
`/summary/<Pxx>`, `/generate/<Pxx>`, `/upload/<Pxx>`, `/check`, `/cycles`
(the history of cycles; `/cycles/return`, `/cycles/archive` and
`/cycles/sync` take its buttons), `/admin/name` (the admin's name, once). Annotator:
`/fetch` (download clips), `/signin`, `/annotate` (and
`/annotate/<position>`), `/done`, `/annotations`. Both: `/` home, `/setup`,
`/docs` and `/docs/<slug>`. A docs page that shows measurements takes the
admin's participant as `?participant=Pxx`; without it the page asks which,
listing those read on this computer. Addresses that pages call in the
background: `/summary/status`,
`/generate/<Pxx>/status`, `/transfer/<kind>/status` (with `?subject=Pxx`
for the admin's upload), `/check/status`, `/check/stop`, `/check/details/<Pxx>`, `/signin/check`,
`/annotate/confirm`, `/done/outcome`, `/clips/<code>/<clip>.mp4`,
`/whoami`, and `/dev/stamp` in developer mode only.

The admin's pages for a participant show what has been made for it. They
do not read its videos (the check does), and they cut clips only when the
three steps before clip generation are done (section 11). One slow job
runs at a time: a page that would cut or upload clips for a participant
while a job is running for another goes back to the table, which says what
is running and for whom.

**Title bar.** Two links for each role: the admin sees *Participants* and
*Docs*, an annotator sees *Annotation summary* and *Docs*. There are no links for the steps of normal use (generating clips,
annotating). Those are reached through the app itself: the home page opens
the page that matches the state of the clips (section 1), and pages offer
the next step as a button when it is available.

**Annotation summary** (`/annotations`). For the signed-in rater: how many
clips there are, how many are labelled, the count of each label for each
arm, and where the annotation file is. It shows a "Start annotating" or "Continue
annotating" button only when every clip has been generated and the settings
match.

**Docs** (`/docs`). Everything about how the method works and what to watch
for lives here, not in the title bar. The contents page lists the pages in
reading order, in groups. `parkour/docs.py` is the one list that decides the
groups, the order, the addresses (`/docs/<slug>`) and "previous" and "next".

| Group | Page | Address | Needs the videos read |
|---|---|---|---|
| How the app works | From videos to clips (starts with the folder layout: source, output and shared folders, and names the file each step reads and writes) | `/docs/clips` | No |
| The timestamp problem | Some timestamps are late | `/docs/timing-problem` | No |
| | What this participant's timestamps show | `/docs/timing-evidence` | Yes |
| | The rule the app uses | `/docs/timing-rule` | Yes |
| | What the rule does not settle | `/docs/timing-open` | No |
| Using the results | What to keep in mind | `/docs/interpreting` | No |

- Every docs page has the same frame (`templates/docs/base.html`): links to
  the previous and next page at the top and at the bottom, and the page's
  sections listed in a column on the left. `app.js` builds that list from
  the page's `h2` headings and marks the section being read.
- The docs pages are the only explanation of the method. There is no
  separate text copy (`docs/HOW_IT_WORKS.md` was removed), so there is
  nothing to keep in step with them except the code.
- A docs page never writes out a value that is set in `study.toml` (number
  of clips, clip length, gap limit, number of labels). It prints the value
  handed to it by `docs.settings()`, so a change to `study.toml` shows on
  every page.
- **Lateness** is measured in `lag.py`: a frame was filmed no later than its
  own stamp, and no later than any later frame's stamp minus the frames
  between at the nominal frame rate (looking 60 s ahead). The stamp minus
  that limit is the least the stamp can be late. It is a measurement only.
- A frame is **removed** if no allowed window can contain it, and **kept**
  otherwise.
- **Missing frames** are reported apart from late stamps: how far the
  session's frame count falls behind its stamps, how much of that is at
  changes of video file and how much inside videos, and how many allowed
  windows span more than `window_seconds` by their own stamps. The rule
  does not remove such windows; whether it should is open (`CLAUDE.md`).
- Pictures marked "Made-up example" come from `timing_sketch.py`, a small
  model of the recorder. Pictures marked "Measured" come from
  `timing_report.py`. Orange always means a late stamp or a removed frame.
- The figures for the six participants on the rule page are fixed text from
  the survey of 19 November 2026 (see `CLAUDE.md`); they name no participant.
- Charts are plain SVG and HTML drawn by the templates. Pointing at a chart
  shows the value under the pointer in a line below it.

## 4. Sampling

- A window is a fixed number of consecutive frames lying wholly inside one
  video file: `window_seconds` from `study.toml` times the video's nominal
  frame rate, so 30 frames for 1 s at 30 fps. Every clip plays for exactly
  `window_seconds`.
- **Timestamp rule.** The recorder sometimes stamps frames late, by up to
  several seconds; a late stretch shows as a pause in the stamps followed by
  repeated stamps. A window is allowed only if no frame in it repeats the
  previous frame's stamp and no step between its frames is longer than
  `max_step_seconds` in `study.toml` (0.1 s). Windows that fail are never
  sampled; nothing is corrected. The rule is in `timing.py`, and the
  background is in `CLAUDE.md` under "Parked problems".
- A window may start at any frame that leaves it allowed (frame 96, say,
  which is 3.2 s in). There is no fixed 0 s, 1 s, 2 s grid.
- **Share from task video.** `task_share` in `study.toml` (0.7) is the share
  of clips taken from task video; the rest come from unlabelled video. With
  500 clips that is 350 and 150. The two kinds are sampled separately. If
  one kind cannot supply its number, fewer clips are made; the other kind
  does not make up the difference, and the summary page says so. Without
  `task_share`, clips are drawn from all videos together.
- Within each kind, windows are drawn one at a time, with every allowed start
  in every video equally likely, so longer files contribute proportionally
  more.
- Because task video is a small part of a recording (about a seventh in the
  participant used so far), the clips over-represent it. Figures for the
  whole session need the two kinds weighted by their share of the recording.
- Windows do not overlap one another: a draw that would share a frame with a
  window already chosen is discarded and drawn again.
- `start_time` and `end_time` in `segments.csv` are the timestamps of the
  window's first and last frame, so they are one frame short of
  `window_seconds` apart.
- Up to `n_segments` per subject (`study.toml`). It is set low while the
  app is being tested; 500 is the number planned. Fewer are made if the
  subject has less usable footage.
- The random seed for choosing windows is fixed in `study.toml`, so every
  rater gets the same windows and clips for a given subject (see decision A).

`segments.csv` columns: `segment_id, video_file, start_frame, end_frame,
start_time, end_time, task`.

## 5. Clip extraction

- ffmpeg cuts each window by frame number and re-encodes to H.264 MP4, since
  browsers cannot play XVID. It seeks straight to the first frame instead of
  decoding from the start of the file; this was checked to return exactly the
  same frames, about 50 times faster on the longest video.
- Audio is dropped.
- ffmpeg comes from the `imageio-ffmpeg` package, so nothing is installed
  system-wide.
- Extraction runs in a background thread. The page polls for progress.
- **Signs of life.** A clip can take 10 to 30 seconds to cut, and nothing
  else on the page changes meanwhile. So the status text has a small dot in
  front of it that pulses while the app reports it is working, and the total
  time beside the heading (next point) ticks up every second. Both come from
  the app's answers, so they stop when the app stops; the text then says
  contact was lost.
- **A slow clip.** The status line says nothing about how long the current
  clip is taking, unless it is taking much longer than usual. Then it adds
  "· this one is slow, 2 min 16 s so far". A clip counts as slow once it has
  taken at least a minute and more than three times the average clip so far;
  the first clip, with nothing to compare with, after two minutes. Reading
  the videos and choosing the clips are never called slow.
- **Time spent.** Beside the "Progress" heading, in thin text, the page shows
  the time spent generating in all and a rough guess of the time left
  ("12 min 40 s so far · about 19 min left"); when finished, "took 1 h 52 min
  in all". The total covers everything the job does (reading the videos if
  needed, choosing the clips, cutting) and is cumulative over every run: it
  is saved to `generation_time.json` in the clip folder after each step, so
  it carries on after the app is stopped and started. Time while the app is
  closed is not counted, nor the time on a clip that was interrupted and has
  to be cut again. The guess of the time left uses the average time per clip
  so far, so it is available straight after a restart.
- Under the progress bar, the status text sits on the left. At the right
  edge, on the same row, a small live bar splits the clips cut so far into
  task video and unlabelled video. It is a quarter of the progress bar's
  width, thinner and paler than it, with the count and percentage of each
  kind above its ends and a thin mark where the split is planned to end up.
  Clips are cut in time order, so the split moves about before it settles on
  the mark. On a narrow screen the small bar drops below the text.
- When every clip is cut, the page reloads once and then shows two more
  things. An "Upload to RDM" button while the clips are only on this
  computer (the page is the admin's, so it has no button to annotate). And a list of
  all the clips in several columns, each with its clip number and the time
  its first frame was recorded, in time order, so it can be seen that no
  clip was generated twice. Above the list the page states the check made on
  frame numbers: that no two clips share a frame, which two clips come
  closest and by how many frames, and the smallest gap between two start
  times.
- `segments.csv` and `design.toml` are written before any cutting starts. A
  resumed run reuses that list and does not draw new windows.
- Each clip is written under a temporary name and renamed when finished, so a
  clip with its final name is always complete.
- Resume is automatic: on start, the app cuts only the clips that are missing.

## 6. Annotation

- **Sign-in.** Once the clips are ready, and never before, if `local.toml`
  has no rater yet the app asks for the rater's
  name once, cleans it into a file-safe form and saves it there.
- The clip loops, muted. Five labels, keys `1`–`5`: the four FAABOS
  categories and "Unknown / arm out of view".
- **Each clip gets two labels, one for each arm.** Right and left always
  mean the participant's own right and left.
- **Layout.** The clip is in the middle with a set of the five labels on
  either side. The rater is looking at the participant, as a clinician
  looks at a patient, so the participant's right arm is on the left of the
  picture when they face the camera. The right arm's labels are therefore
  on the left of the clip and the left arm's on the right. The page reminds
  the rater that when the participant turns away the arms swap sides on the
  screen, and to follow the body. The order of the two sets is
  `annotations.ARMS`.
- **Labelling.** `A` or `R` chooses the right arm, and `F` or `L` the left
  arm (capital or small). `A` and `F` are there so that the hand resting on
  `1`–`5` does not have to move; `R` and `L` are the initials. The keys are
  `annotations.ARM_KEYS` and are shown on each arm's heading. Only then do
  that arm's labels work: `1`–`5` gives it a label, or one of its labels is
  clicked. No Shift is needed. The other arm's label buttons are off, and so
  are both arms' until an arm is chosen. A number, or a click on a label
  that is off, does nothing, and the page says to choose an arm first. Each
  new clip starts with no arm chosen, so a stray number or click cannot
  label anything. The label an arm already has stays clearly marked while
  its buttons are off.
- **Moving on is the step that records.** Choosing a label only marks it on
  the page. The clip stays on screen showing both choices, so a wrong press
  can be put right. The rater moves on with the Next button or the right
  arrow key, and only when both arms have a label; that writes both labels
  together into the clip's row. Pressing Next on a clip whose labels have not
  changed writes nothing. The left arrow key, or Previous, goes back one
  clip, showing the labels saved for it. A rater can go back to any clip and
  forward as far as the first unfinished one.
- **A press on Next is answered at once.** The line under the clip says
  "Saving…" (or "Saved. That was the last clip…") and the button dims, so
  the rater is never left wondering whether the press was taken.
- **What is not saved.** Labels marked but not confirmed with Next are
  dropped if the rater goes back, or closes the page or the app. At most
  one clip has to be labelled again. This is accepted in exchange for a
  label file with one clean row per clip.
- The page shows only the clip, its place ("Clip 8 of 500") and a progress
  bar. It does not show the task or the video file, so the rater is not led.
- **A clip from an earlier set must never be shown.** Clip numbers are
  reused every time clips are generated, so the same number can mean a
  different clip. Two things guard against a browser showing an old one. The
  address of every clip carries a short code for the set
  (`/clips/<code>/seg_0007.mp4`); the code is made from the list of clips,
  the settings and the moment the list was written, so it changes whenever
  clips are generated again, and an address with an old code is refused. And
  the browser is told to store nothing (`Cache-Control: no-store`), with no
  fetching of the next clip in advance.
- Presentation order is shuffled per rater, seeded from the rater's name.
- **The label file has exactly one row per clip.** Columns: `segment_id,
  right_label, left_label, rater, annotated_at`. A clip counts as labelled
  once it has a row. If a clip's labels are changed, its row is rewritten;
  no row is added. The file is rewritten safely: the new version is written
  under a temporary name and then swapped in.
- **The file name says where things stand.**
  - `<subject>_<rater>_annotations.csv`, with no date, is work in progress.
    It holds changes that have not been saved, and is what the app shows.
  - `<subject>_<name>_annotations_<YYYYMMDD-HHMMSS>.csv` is a save. The same
    name is used on the RDM. If only dated files exist, the newest is what
    the app shows.
- **Saving.** When every clip is labelled and the rater reaches the
  finished page, the undated file is given its dated name. That is the
  save; the date and time are that moment. It happens on the rater's
  computer whether or not the RDM can be reached. The dated file is then
  copied to the RDM under the same name (ICORR section).
- **A change after a save** starts a new undated file: a full copy of the
  newest dated file with the changed row rewritten. Dated files are never
  touched, so they are the record of what was saved before. The new file is
  saved under a new date and time the next time the finished page is
  reached, including after the app has been closed and started again.
- A change made before the first save leaves no trace: the row is simply
  rewritten.
- A label file with an earlier layout (one label per clip, or one row per
  arm) has other columns. Its rows are not used. When the first new row is
  saved, that file is renamed with `_older_layout_` and a date in its name,
  never deleted, and a fresh file is started.
- On reopening, the app goes to the first clip that still needs a label.
- When every clip has both labels, a page shows the count per label for
  each arm and where the file is.
- The annotation summary (section 3a) shows the same counts at any time,
  with progress, and is the only place outside the home page that offers
  annotation.

## 7. Code layout

```
run.bat             double-clicked by annotators: downloads uv, Python and the packages into .runtime/ on first start, then starts the app and opens the browser
admin.bat           double-clicked by the admin: marks this computer as the admin's in local.toml, then does what run.bat does
run_check.ps1       used by run.bat: finds out which copy of the app, if any, is already on the port
.gitattributes      keeps the .bat files with Windows line endings
.runtime/           what run.bat downloaded (ignored by git)
pyproject.toml      pinned Python version and packages
uv.lock             exact package versions, written by uv
.python-version     the Python version uv downloads
tests/              unit tests (standard-library unittest, no participant data)
study.toml          every design choice: labels, segment count, share from task video, window length, seed, sampling strategy, timestamp rule, clip quality; and names that are not part of the design: the earlier set's shared folder, the cycles' folder, and the current cycle
local.toml          study folder, `role`, the person's `name` (one line for both roles: `role` says what they do), and for an annotator the participant (`subject`) and the name used for uploads; written by the app (ignored by git). Optional `clip_limit` for testing with a few clips
app.py              Flask routes only; no logic
reset.py            run by hand: clear a subject's clips and set its labels aside, to start afresh
report.py           run by hand: write the report on a subject's videos (videos.csv, videos.html)
slides.py           run by hand: make the presentation from the report (needs Quarto)
parkour/
    config.py       load study.toml and local.toml
    vidt.py         decode .vidt timestamp files
    dataset.py      find subjects and videos; frame times per video; the only module that knows the folder layout
    loader.py       read a subject's videos once, in the background, with progress; reuse the saved result
    recording_store.py  save what was read from a subject's videos, and load it on later starts
    share.py        the shared folder on the RDM: clips as one zip, up and down, and the set id
    shared_ratings.py  ratings in the shared folder: names in use, uploading with date and time
    transfer.py     run an upload or download in the background, with progress
    timing.py       which windows have trustworthy timestamps
    lag.py          measure how late each timestamp is (for the docs pages only)
    timing_report.py  numbers and series for the docs pages on timestamps, from a subject's videos
    timing_sketch.py  a made-up recording for the diagrams on those pages
    chart.py        axis and tick helpers for charts drawn as SVG
    docs.py         the list of docs pages: groups, order and addresses; the study.toml values they quote
    summary.py      build the data summary
    sampling/       one file per sampling strategy, chosen by name in study.toml
    clipset.py      a subject's clip folder: segments.csv, design.toml, which clips exist, time spent, and the two set codes
    extract.py      cut clips with ffmpeg in a background thread; progress tracking
    fmt.py          format values for display
    devreload.py    developer mode (`app.py --dev`): tell the open page when the app's files change
    cycle.py        the four steps (check, clean-up, approval, clip generation) and whether clips may be generated
    cycle_paths.py  where a cycle's files are: the same layout on this computer and on the RDM
    mirror.py       keep the cycles' folder here and on the RDM in step, both ways
    admin_lock.py   one admin works in the cycles' folder at a time: the lock on the RDM
    cycle_history.py  the history of cycles (cycles.csv), archiving a cycle, and the sync that has to know both
    annotations.py  a rater's clip order; read and append the annotation CSV (two labels per clip, one for each arm)
    reset.py        what a reset removes, keeps and sets aside
    video_report.py       the report: one row of measured facts for each video
    video_report_page.py  the report as one page that opens by itself, with the plots
    slides.py             the numbers, table and figures the presentation is made from
    overall_figures.py    two pictures of all participants together: repeats a minute, frame rate a second
    jumps.py              the jump page's material: which videos are jumps, the .mp4 copy, the sensor data cut from the APDM file
templates/          base, setup, unreachable, transfer, signin, loading, summary, generate, mismatch,
                    annotate, done, _upload_outcome (part of done), annotation_summary
templates/docs/     the docs pages: shared frame, contents, figures, one file per page
static/             style.css, app.js, fonts/
data4annotation/    the earlier set's clips and annotations, _archive/ (labels set aside by a reset), and the cycles' folder (Annotation-Parkour/), which mirrors the one on the RDM. All ignored by git
```

Source videos are read from the folder set in `local.toml`: the mapped RDM
drive or a local copy. Clips and annotations are written to
`data4annotation/` inside the repo folder.

Third-party packages: Flask, imageio-ffmpeg and h5py (h5py only to read the APDM sensor files for the jump page, section 12). Everything else is the
standard library.

## 8. Look and feel

A button whose form makes the app wait on the network drive (the Continue
button on the set-up page) carries `data-busy`. Once pressed it shows a
spinner and says what is happening, and cannot be pressed twice, until the
next page arrives. A button that sits beside other things ("Look again"
on the participants page) also carries `data-busy-fixed`: it keeps its
exact size while waiting, and shows no extra note, so nothing beside it
moves. "View" in the table is a plain link and has no waiting state.

White page, hairline rules, compact spacing. Colours come from the UQ brand
palette: purple (`#51247A`) for the title bar, titles and task video, and the
UQ greys for rules and unlabelled video. Typefaces are UQ's web fonts:
Montserrat for headings and figures, Roboto for text. Both are bundled in
`static/fonts/` with their licences (as is Nunito, which only the slides use,
for their text), so the app needs no internet after the
first run. The title bar stays at the top of the window while scrolling. Pages
that are read (setup, messages) sit in a narrow centred column; pages that
show data (summaries, docs) use the window width, up to about 1230 px. A
docs page has its sections in a column on the left that stays in view;
beside it, text, boxes, tables and pictures all run the same width, so
every block ends at the same right edge. Docs pages explain with worked
examples in real numbers and do not use everyday comparisons.
Orange is used for one thing only: a late timestamp or a removed frame, in
the docs figures. No front-end framework and no build step: plain HTML, one
stylesheet, one small script.

## 9. Build order

Everything is run through `uv` from the first step (`uv run ...`), never
through another Python, so development uses the same pinned Python and
packages the raters will get. `uv.lock` is committed.

1. `pyproject.toml`, `study.toml`, `config.py` (done)
2. `vidt.py`, `dataset.py` (done; first checked against the test recording,
   then moved to the RDM layout and checked against one participant)
3. `loader.py`, `summary.py` and their pages (done; needs a hand-written
   `local.toml` until the setup pages exist)
4. `sampling/`, `timing.py`, `clipset.py`, `extract.py`, generate page with
   progress, and the settings-mismatch page (done). Cutting from the RDM over
   the VPN was timed at about 27 s per clip, so 500 clips take nearly four
   hours. Until that is sped up (cutting several clips at once is the
   obvious way), `clip_limit` in `local.toml` makes the app work with only
   the first few clips for testing.
4a. Docs pages: `docs.py`, `lag.py`, `timing_report.py`,
   `timing_sketch.py`, `chart.py`, the contents page and six pages (done;
   checked on one participant). Annotation summary page (done).
5. `annotations.py`, sign-in, annotate and done pages (done; checked on 25
   clips of one participant). Since changed to two labels per clip, one for
   each arm, saved as one row when the rater presses Next (done; keys,
   clicks and arrows checked in a browser)
5a. ICORR sharing: `share.py`, `shared_ratings.py`, `transfer.py`; the setup,
   download, upload and "not reachable" pages; the name check at sign-in;
   ratings uploaded from the finished page (done; checked against a folder
   standing in for the RDM, not yet against the RDM itself)
6. Styling pass
7. `run.bat` (done). Double-click to start. On first start it downloads uv
   into `.runtime/`, and through it Python and the packages, also into
   `.runtime/`, so nothing is installed elsewhere; then it starts the app and
   opens the browser when the app answers. One copy runs at a time, on one
   port. Before starting, `run.bat` asks whatever is on the port which copy
   it is (`run_check.ps1` asks the app's `/whoami` address, answered by
   `parkour/instance.py`): this copy, so only the browser is opened; a copy
   in another folder, so the folder is shown and the person is asked whether
   to close it and start this one (and told if it is in the middle of slow
   work); or a program that is not the app, which is named and never
   closed. `.gitattributes` keeps its Windows line endings,
   including in a ZIP downloaded from GitHub. Rater instructions are in the
   README.
8. First-run test (done once, on the development computer): a fresh copy of
   the repo with no `.venv/`, `.runtime/` or settings was started with
   `run.bat` with no uv on the PATH. It set itself up in about 70 s (301 MB)
   and a second start took 6 s; its tests passed. Still to do: the same on a
   computer that has never run the app. Original note: a fresh copy with no `.venv/` or
   `.runtime/`, ideally on a computer that has never run the app

## 10. Decisions

Many of these will change once the study design for the full dataset is
final. Design choices therefore live in one settings file (`study.toml`), not
in the code.

### Decided

| | Question | Decision |
|---|---|---|
| A | Should both raters label the same windows? | Yes. The seed for choosing windows is fixed, so all raters get the same clips for a subject. The order in which clips are shown is shuffled with a seed from the rater's name. |
| B | The category labels | FAABOS: Task-related functional, Non-task-related functional, Non-functional, No activity/movement. Wording taken from the literature; to be checked against the study protocol. |
| O | Fifth option | Yes: "Unknown / arm out of view". |
| E | Number of windows | Up to 500 per subject is the plan. The number in use is `n_segments` in `study.toml`, set low while the app is tested. |
| F | Where the source videos are | On the RDM, read through the mapped drive. The path is set in `local.toml`. Clips and annotations stay in `data4annotation/` in the repo folder. |
| M | How `uv` arrives | Downloaded by `run.bat` on first run into `.runtime/` beside it, with Python and the packages. Nothing is installed elsewhere on the computer. Not committed. |
| N | GitHub repo | Private. Access is given to the appropriate people. |
| P | Rater machines | Most likely 64-bit Windows. `run.bat` is Windows only. |
| C | Which videos to sample from | All video, task and unlabelled. Within each kind, every allowed clip is equally likely; the mix of the two kinds is fixed (decision AD). |
| D | What the rater sees | The 1 s clip only, looping. No context clip. Each clip is labelled twice, once for each arm (section 6). |
| G | Web server | Flask. |
| H | How raters start the app | Download the repo from GitHub and double-click `run.bat`. It uses `uv` to fetch Python and the packages on first run, so the first run needs internet. No PyInstaller `.exe`. |
| I | Third-party packages | Flask and imageio-ffmpeg, and from 2026-12-16 h5py, for one job: reading the APDM sensor files for the admin's jump page (section 12). Nothing else uses the sensor files. |
| J | Storage | CSV only. No database. |
| K | Participant data and GitHub | Never committed, and that includes subject names and the RDM path. `data/`, `data4annotation/`, `private/`, `local.toml` and the downloaded runtime are ignored by git. |
| Q | Page order | One-time setup: data source, source folder (if source videos), subject. Then, on every start, the page that matches the state of the clips. The rater's name is not part of setup: annotation only becomes relevant once the clips exist, so the name is asked then, once. See section 1. |
| AB | What the title bar links to | Participants (admin), Annotation summary (annotators) and Docs only. Generating and annotating have no link; the app opens them when they are available. Everything that explains the method or its problems is a docs page. See section 3a. |
| R | Where the setup values are kept | All in `local.toml`, written by the app once. No separate rater file. Changed by hand; no reset link for now. |
| T | Raters with ready-made clips and no RDM access | Handled by the first setup question. The clips route asks for no path and goes straight to annotation. |
| U | Interrupted generation | Resumes automatically from the first missing clip, reusing the saved window list. |
| V | Clips made with different settings | Any difference from `study.toml`, labels included, stops the app with a message. The clips are cleared with `reset.py`, run by hand; the app never deletes clips. |
| AC | Starting afresh | `reset.py` deletes a subject's clips, `segments.csv`, `design.toml` and the two small notes that go with them, and moves annotation files to `data4annotation/_archive/`. Labels are never deleted. |
| W | Mapping the RDM drive | Done by the rater in Windows. The setup page shows short instructions. |
| X | Participants with session subfolders | Left out of the subject list for now. Only participants whose videos sit directly in `Video/`, with no subfolders there, are offered. |
| Y | Length of a clip | A fixed number of frames per video: `window_seconds` times the nominal frame rate. Every clip plays for the same time. |
| Z | Late frame timestamps | Quickest fix for now: windows containing a repeated stamp or a step over 0.1 s are never sampled. No times are corrected. A proper fix, and syncing to the sensors, are parked (see `CLAUDE.md`). |
| AA | Participant for the first paper | One participant, the one whose timestamps are least affected. The subject in use is set in `local.toml`. |
| AD | Mix of task and unlabelled clips | 70% of clips from task video and 30% from unlabelled video, for now (`task_share` in `study.toml`). The two kinds are sampled separately. |
| L | Guarding against design changes | Settings in `study.toml`; sampling strategies swappable by name; `dataset.py` is the only module that knows the folder layout; each generated set saves a copy of the settings and seed it was made with. |

| AE | Who does what | Two roles. An admin checks the data and makes and shares the clips. Annotators only annotate. See section 11. Agreed and built 2026-12-15. |
| AG | The four steps | Complete check, clean-up, admin approval, clip generation: in that order, each only after the one before, always for all participants together. Only the most recent complete check counts. A participant added later gets the most recent complete cycle applied. The admin approves, and the admin's name is logged. Clip generation is last and costly: once, for everyone. Agreed 2026-12-15. See section 11. |
| AH | Cycles | One pass through the four steps is a cycle, named in `study.toml`. Everything cycles make is in one folder ("Annotation-Parkour") with the same layout on this computer and on the RDM, kept in step both ways; the earlier set is kept apart and left as it is. Returning to a name used before always starts it afresh, after archiving what it held (zip on the RDM; clips left out, their list kept). Every change and archiving is a row in `cycles.csv`. One admin works in the folder at a time, by a lock on the RDM that carries the admin's name. Agreed 2026-12-15. See section 11. |
| AF | The data check | Always all participants, under one set of rules, started from one button. Never one participant alone. See section 11. Agreed 2026-12-15, not built. |

### Still open

- What "clean-up" of the data covers, between the check and the admin's
  approval (section 11). To be decided with the group.
- **To do, not started: which annotator labels which participants.** To be
  discussed at the group meeting on 16 December 2026 (it is a slide in the
  presentation). The idea: the admin makes a list of participants for each
  annotator, kept in the shared folder on the RDM; an annotator sees only
  the participants on their list and labels them in any order. To settle:
  does every annotator label every participant, or a share of them; how
  much overlap between annotators is wanted, to measure agreement; who
  makes the lists. Two things follow in the app. The rater's name has to
  be asked at the start, not once clips are ready. And the list is a
  filter, not a lock: anyone who can open the RDM folder can see every zip.
- **Half done: drop `subject` from `local.toml`.** Done for the admin on
  2026-12-15: every admin page names its participant in its address
  (section 3a). Not done for annotators: an annotator's computer still
  works on the one participant in `subject`, set on the set-up page. The
  rest waits for the decision above: an annotator's home page would list
  the participants they can label, with progress for each. Two annotators
  have already uploaded ratings for the current participant, so the
  labelling flow should not change under them without a full test on a
  fresh copy.

## 11. Roles and the data check (agreed 2026-12-15; roles built, the rest not)

This changes the user flow in section 1. Step 1 below (the roles) is built.
For the rest, sections 1 to 9 still describe what the app does.

### Two roles

**Annotator** (the default). Sets the study folder, fetches the shared
clips, signs in, annotates, uploads. Nothing else. If no clips are shared
yet, the app says nothing is ready to annotate and stops. The title bar
shows Annotation summary (the annotator's own work only) and Docs (all
pages).

**Admin.** Does everything that comes before annotation, and does not
annotate. The admin pages are turned on by a setting in `local.toml`, set
by starting the app with a separate `admin.bat`. Annotators only get
`run.bat`. It is a setting, not a password: the code sits on every
computer, so a password would stop nobody.

### The four steps every participant's data goes through (agreed 2026-12-15; not built)

| | Step | What it is |
|---|---|---|
| 1 | **Complete check** | Read the videos, make the data summary and run every check, for all participants. |
| 2 | **Clean-up** | Not defined yet. To be decided with the group. |
| 3 | **Admin approval** | The admin approves the checked and cleaned data. The admin's name is logged with it. |
| 4 | **Clip generation** | Clips are cut. |

After these the admin shares the clips on the RDM, and later sees the
ratings annotators upload.

Rules:

- **Strict order.** A step cannot be started before the one before it is
  finished. The app is to keep each step's button off until then.
- **All participants together.** Every step is done for all participants,
  never for one alone. The four steps done once, for everyone, are a
  *cycle*.
- **Only the most recent complete check counts.** Earlier checks do not.
  Checks are not meant to be run again and again.
- **A participant added later** gets the most recent complete cycle
  applied to it: the same rules, the same clean-up decisions, the same way
  of generating clips. Adding a participant does not start a new cycle
  for everyone.
- **Approval.** Given by the admin. The log records who approved, and
  when.
- **Steps 2 to 4 belong to one check, named by its ID** (the date and
  time it was started). Each step records that ID with what it makes:

  | Step | What it records |
  |---|---|
  | Clean-up | the check its decisions were made against |
  | Admin approval | the check and clean-up that were approved, the admin's name, the time |
  | Clip generation | the check the clips were made from, saved with the list of clips |

  Ratings belong to clips, so they trace back to the same check. The app
  refuses a step whose earlier steps belong to another check. A new check
  in the same cycle resets the later steps: clean-up and approval made
  against the earlier check no longer count, and the page says so. Every
  page of a step names the check's ID, as the Participants page and each
  participant's summary already do. (Agreed 2026-12-15. The summaries
  name their check now; steps 2 to 4 are not built.)
- **What exists now is left as it is.** The clips, checks and summaries
  made so far are not changed, moved or deleted. Everything a cycle makes
  (checks, summaries, clips) goes in the cycles' folder (below), in a
  folder named after the cycle. The `[cycle]` settings in `study.toml`,
  like the shared folder's name, are left out of the design check
  (`clipset.NOT_DESIGN`).

Not settled:

- What clean-up covers. The source videos on the RDM are never changed,
  so it has to be a saved list of decisions that clip generation obeys.
- How an annotator's app knows which set of clips is the current one.

What is built of this (`parkour/cycle.py`, 2026-12-15):

- **The order is enforced for clip generation.** Clips can be generated
  only when the most recent check is complete and was made with the present
  rules, and clean-up and approval are done. Clean-up and approval do not
  exist yet, so clip generation is locked for now. The "Generate clips"
  button is off and says why; a run that was cut off is not resumed; a
  press on an old button starts nothing.
- **The admin's home page shows the four steps** above the table, each
  with where it stands.
- **The admin's pages show what has been made and start nothing.** A
  participant has a "View" link only if its videos have been read on this
  computer or it has clips. The data summary never reads videos itself:
  that is the check's job. "Read the videos again" is gone from the
  summary for the same reason.
- What was made before stays and can be viewed and shared as before (the
  clips already labelled, their summary, the upload to the RDM).

- **One folder for everything the cycles make, the same in two places**
  (`parkour/cycle_paths.py`). Its name is `folder` under `[cycle]` in
  `study.toml` ("Annotation-Parkour"). It is separate from the earlier
  set's shared folder (`[share] folder`, "ICORR27 Annotate"), which is left
  exactly as it is.

  ```
  data4annotation/Annotation-Parkour/     on this computer, where the app works
  <study folder>/Annotation-Parkour/      on the RDM, kept in step with it

      cycles.csv                 the history of cycles
      cycle-archive/             zips of archived cycles
      cycles/
          <name>/                one folder for each cycle, named after it
              checks/<date-time>/    the data checks
              readings/<Pxx>/        the timestamps read from a participant's videos
              jumps/<Pxx>/           the jump videos (.mp4) and their sensor data (.json.gz), for the jump page
              clips/<Pxx>/           the clips               (after step 4; not built)
              ratings/               the annotators' results (not built)
  ```

- **The current cycle is `name` under `[cycle]`** in `study.toml`. It
  becomes a folder name, so only letters, digits, `-` and `_` are allowed;
  anything else is refused. The Participants page is headed "Current
  cycle: <name>", and the data check page names the cycle too. (An earlier
  arrangement put a prefix in front of local folder names; it is gone.)
- **The two folders are kept in step, both ways** (`parkour/mirror.py`,
  `cycle_history.sync`). The rules:
  1. A file that is on one side only is copied to the other.
  2. A file that is on both sides and differs: the one changed more
     recently is copied over the other. This arises only for a running
     check's status and log; everything else is written once.
  3. Nothing is ever deleted by a sync.
  4. Left out: clips (they go to the RDM as one zip per participant, and
     can be cut again), half-written files, the history (it has its own
     rules) and the admin lock.
  5. Every copy is written under a temporary name and renamed, and keeps
     the time its original was changed.

  It runs before a check starts, after each participant in a check, at
  the end of a check, and on "Sync now" on the Cycle history page, which
  also shows when this computer last synced. If the RDM cannot be reached
  the page says so and nothing is changed.
- **A cycle archived on another computer is not carried back.** Before a
  sync, a cycle folder on this computer that was made before that cycle
  was last archived (the history says when) is out of date. It is zipped
  into the archive under this computer's name
  (`<name>_<date-time>_from-<computer>.zip`) and removed, so nothing of it
  is lost and it does not reappear on the RDM.
- **One admin works in the cycles' folder at a time**
  (`parkour/admin_lock.py`). Anything that changes the folder (a data
  check, archiving, changing the cycle) first takes a lock on the RDM,
  `_admin.lock` at the top of the cycles' folder, and gives it back when
  done. The lock holds the admin's name, the computer, what is being done,
  since when, and when the app last reported in. Another admin's app
  shows "Another admin is at work", with those details, and changes
  nothing.
  - While work runs, the "alive" time is rewritten every 30 s. A lock not
    reported on for 3 minutes counts as abandoned (the app was closed, or
    the computer went off). Only then can it be taken over, and only by
    choosing "Take over" on purpose.
  - Two apps reaching for the lock at the same instant: the file is made
    in a way that fails if it already exists, so only one gets it.
  - Looking at pages needs no lock.
- **The admin's name is asked once**, on the first admin page, and kept in
  `local.toml` as `name`. This is the same line an annotator's name is kept
  in: `role` already says what the person does, so there is one line for
  the name, not one per role. (Earlier versions kept an annotator's name
  as `rater`; such a file is brought up to date by itself, once, when the
  app reads it.) It goes on the lock and in the history, and will
  go in the approval log.
- **A check reaches the RDM as it is made** (`check_job.py`). It works in
  the cycle's folder on this computer and syncs as above, so a check
  stopped part-way is on the RDM as far as it got, and readings made on
  another computer are used here. The check page shows both places.
- **Several checks in one cycle.** Each check has its own folder, named
  with the date and time it was started. None replaces another and none is
  deleted. Only the most recent one counts as step 1, and only if it is
  complete and was made with the rules now in `study.toml`; the earlier
  ones stay listed on the check page and can be opened. A later check uses
  the readings already made in the cycle, unless "Read everything again"
  is ticked.
- **Clip generation is the last step and the costly one.** It is done once,
  for all participants, only after every participant's data has been
  through steps 1 to 3. It is not started early for some participants.
- **Annotating will point at a cycle.** An annotator's app will be told
  which cycle's clips to label, and their ratings will go in that cycle's
  `ratings` folder. Not built: annotators still label the earlier set.
- **The history of cycles** is `cycles.csv` at the top of the cycles'
  folder (`parkour/cycle_history.py`). The RDM's copy is the one that
  counts; this computer's copy is enough to see that nothing has changed.
  Columns: `since, name, event, admin, computer, archive`. Rows are only
  ever added. Each row is one event:

  | Event | Meaning |
  |---|---|
  | `started` | A name not used before became the current cycle. |
  | `returned` | A name used before became current again; it held nothing. |
  | `returned-archived` | The same, and what it held was archived first. |
  | `archived` | A cycle that was not current was archived on request. The current cycle did not change. |

  - Changing `name` in `study.toml` is how the cycle is changed. The app
    notices the next time the Participants page, the check page or the
    history page is opened. While the name equals the copy's current one,
    the RDM is not asked.
  - If the cycles' folder is given another name in `study.toml`, the
    history carries over: the RDM has none under the new name, this
    computer has its copy, and the copy is put there.
  - If the RDM cannot be reached when a row has to be added, the page says
    so and nothing is changed. Looking at the history does not need the
    RDM: if it does not answer, the page shows this computer's copy and
    says so.
- **Returning to a name used before always starts that cycle afresh.**
  What it held is archived first. There is no choice to carry on from old
  results: that keeps the app simple, and nothing is lost. Because a slip
  in `study.toml` would otherwise archive a cycle at once, the admin is
  asked to confirm first, in place of every admin page; changing the name
  again backs out, and nothing has been touched. If the cycle's folder
  holds nothing, here or on the RDM, the return is simply recorded.
- **Archiving a cycle that is not current** is offered on the Cycle
  history page, "Archive…" beside every cycle but the current one. The
  admin has to type the cycle's name. It is refused while a data check is
  running. It is recorded.
- **Nothing a cycle made is thrown away.** Archiving puts the cycle's
  folder, `cycles/<name>/`, into one zip:

  ```
  cycle-archive/<name>_<YYYYMMDD-HHMMSS>.zip
  ```

  First anything the RDM holds for the cycle that this computer lacks is
  fetched. The zip is made on this computer and checked, copied to the
  RDM, read back from the RDM and checked again. Only then is the cycle's
  folder removed, here and on the RDM. If any step fails, or the RDM
  cannot be reached, nothing is removed and nothing is recorded. An
  archive is never overwritten.
- **Clips are never archived.** The list of clips is (`segments.csv`: each
  clip's video, frame numbers and timestamps, with the settings in
  `design.toml`), and the clips can be cut again from it. Label files go
  in the zip with everything else.
- Archiving never touches the earlier set, which is not in the cycles'
  folder. Getting something back is done by hand: unzip the archive into
  the cycles' folder. The app does not restore.
- The **Cycle history** page (`/cycles`, linked beside the cycle's name)
  shows what this computer holds for each cycle, then every row of the
  history, the most recent first, with the admin, the computer and the
  archive's name.
- **The admin's table is the current cycle.** One row for each
  participant: whether its videos can be read, whether it is checked (only
  in a complete check made with today's rules; in an unfinished check it
  reads "Looked at"), and clean-up, clips, sharing and ratings, which all
  read "Not yet". Approval has no column: it is for all participants at
  once and is shown in the row of four steps.
- **The earlier set is listed apart**, below the cycle: the participants
  for which something was made before the four steps existed, with what
  was read, the clips here and on the RDM, the ratings, and "View". The
  pages "View" leads to (`/summary/<Pxx>`, `/generate/<Pxx>`,
  `/upload/<Pxx>`) are the earlier set's and say so at the top.
  Annotators' apps still fetch and label the earlier set.

Not built: clean-up, approval and its log, clip generation for all
participants in one go into the cycle's folders, sharing a cycle's clips,
a data summary page for the cycle's reading (the check page shows the
cycle's figures), and switching annotators to a cycle's clips.

The admin home page is a table of all participants in the study folder,
one row each, with the step each has reached.

### The check

- A check covers **all participants under one set of rules**. A check of
  one participant alone is not offered. If the rules change, the check is
  run again for everyone.
- Participants whose videos are in session subfolders are left out for now
  (decision X).
- There is **one Check button**. What it asks depends on the last check:

  | Last check | The button offers |
  |---|---|
  | Stopped part-way, rules unchanged | Continue it / Start a new one / Cancel |
  | Stopped part-way, rules changed | Start a new one / Cancel |
  | Complete, or none yet | "Start a new check of all participants?" Yes / Cancel |
  | Running now | No question: the live progress |

- **A running check can be stopped at any time** with "Stop the check" on
  its page. It stops at the next file, within a few seconds: the files not
  yet started are dropped, and the participant being read is left
  unfinished. The participants already done are kept. The log says it was
  stopped by the admin, and the check can be continued later. Closing the
  app stops a check in the same way.
- **Continue** keeps the participants already finished, redoes the one that
  was cut off from its start, then does the rest, in the same folder. The
  log records the restart.
- **A new check** gets a new folder. Old checks are never deleted.
- A check has a slow part (reading files from the RDM) and a fast part
  (applying the rules). A new check **reuses the files already read**,
  unless the box "Read everything again from the RDM" is ticked.
- **Progress is verbose**: one line for each file read, with the count and
  the time, shown live on the page and written to the log. Each
  participant's report can be opened as soon as that participant is done.
- If the study folder cannot be reached, the page says so and nothing is
  started.

### Where a check is kept

```
<cycles' folder>/cycles/<name>/checks/<date and time started>/
    rules.json          the rules the check used
    status.json         who is to be checked, who is done, and the summary:
                        one set of figures for each finished participant
    log.txt             every line of progress, with the time
    <Pxx>/videos.csv    one row for each video of a participant
    <Pxx>/videos.html   that participant's detailed summary, as a page
```

The summary for a participant is: number of videos, number of frames,
repeated timestamps, gaps over the limit, the longest step, and videos with
no timestamps. It is kept inside `status.json`, under `results`, not in a
file of its own. The pages are drawn by the app from these files. The same
files are on the RDM, in the same place inside the cycles' folder.

**The detailed summary** of a participant (`videos.html`) is the page
`report.py` makes for the earlier set: every video in a table, the plots,
and what each column means. The check writes one for each participant it
finishes. For a check made before that was so, the page is made the first
time it is asked for, from the reading the cycle kept; nothing is read from
the RDM. It is about 2 MB a participant. **Each summary says what it
belongs to**, at the top: the cycle, the check's ID, when the check started
and the rules it used, so a page read on its own, or copied elsewhere, can
be traced. In the table of videos two problems are coloured apart, each on
its own cell: orange for a surplus at the start over 100 ms, purple for a
longest step over the gap limit in `study.toml`; a key above the table
counts the videos with each, and each video's own section uses the same
colours. The row under the pointer is shaded light grey, and its coloured
cells keep their colour. A page made by an earlier version is made again the next time its
link is clicked. The page `report.py` makes says "The earlier set. Not part
of any cycle or check."

**The current check** is the most recent one started in the cycle,
finished or not. The Participants page names it under the cycle ("Current
check: <date-time>"), with when it started, whether it is running, stopped
before the end, complete, or complete but out of date, and how many
participants it has done. Each participant it has finished has a "Details"
link there, and on the check page, which opens that participant's detailed
summary in a new tab (`/check/details/<Pxx>`). **Only the current check's
summaries are offered.** Earlier checks stay on disk and in the list on the
check page as a record; their detailed summaries are not shown in the app.

### What is checked, for each participant

Files:

1. Folder layout: videos directly in the video folder, or in session
   subfolders.
2. Every `.avi` has a `.vidt`, and the reverse.
3. Frames in the `.avi` equal timestamps in the `.vidt`.
4. `experiment_details.json` is there and names every task video.
5. The jump recordings at the start and end are there.

Timestamps, for each video:

6. Repeated timestamps: how many, and the longest run in a row.
7. Gaps over the limit: how many, and the longest step.
8. Timestamps that go backwards.
9. Wait: first timestamp minus the time in the file name.
10. Time since the end of the video before.
11. Surplus of frames at the start.
12. Missing frames after the start, and the frame rate by the timestamps.
13. Lateness: the worst, and the share of frames over 0.2 s late.

Session:

14. Length, number of videos and frames, time with no frames.
15. Share of clips the current rule keeps, and tasks left with no clip.

Pictures (reads the `.avi`, the slowest part):

16. For each repeated timestamp: is the picture a copy of the one before,
    or a different picture? Judged by the bytes the frame takes in the file.

### Order of building

1. Roles: `admin.bat`, the setting, annotators kept out of the data summary
   and generating, the admin kept out of annotation (done; tests in
   `tests/test_roles.py`).
2. Admin home: the table of participants (done; `parkour/participants.py`,
   `/participants`, tests in `tests/test_participants.py`). One row for
   each participant folder: whether its videos can be read (directly in
   the video folder, in session subfolders, or none), when they were read
   on this computer, the clips on this computer, whether clips are on the
   RDM, and who has ratings there. Above the table are the four steps and
   where each stands. "View", shown only where something has been made,
   is a link to that participant's own pages (the clips, or the data
   summary); nothing is written to `local.toml` and nothing is started. The admin's setup asks for
   the study folder only. Asking the RDM took 43 s for 16 participants
   over the VPN, so the answer is saved in
   `data4annotation/participants.json` with its time and asked again only
   with "Look again". The table has no column for the check yet (step 3).
3. The check: the button and its questions, the dated folder, the live log,
   continue or new, the saved rules, reuse of files read.
4. The 16 checks, a report page for each participant and one summary across
   them. `report.py` becomes a thin command over the same module.
5. Generating clips is blocked until a check matches the current rules.

Docs pages, the `.md` files and tests are updated with each step. The long
run on the RDM starts only at step 4, when the user says so.

## 12. The jump page (built 2026-12-16, on the `jump-sync` branch)

Each session starts and ends with a jump task, recorded so that the video
can be lined up with the sensors. This page is for looking at a jump in
both: it plays one jump video with one sensor's data under it.

- **Where.** `/jumps/<Pxx>`, admin only, linked from the Participants page
  beside the current check. `parkour/jumps.py`, `templates/jumps.html`.
- **Who.** Only participants the current check has finished.
- **Which videos.** The tasks named under `[jump]` in `study.toml`
  (`start_task`, `end_task`), found in the cycle's saved reading. A
  session can hold more than one video of a jump; all are offered.
- **Sensors.** `<Pxx>/APDM/` holds one `.h5` (HDF5) for the session: 14
  sensors, each with a body place as its label, accelerometer (m/s²),
  gyroscope (rad/s) and magnetometer at 100 samples a second, and a time
  for every sample in unix microseconds, the same form as the video
  timestamps. Looked at for one participant's file header only.
- **What is shown.** The video, at normal, half, quarter or one-tenth
  speed, with stepping one frame at a time. Under it, `plot_seconds` of
  one sensor's accelerometer or gyroscope, three axes. The middle of the
  plot is the timestamp of the frame on screen. Small marks along the top
  show each video frame's timestamp, so gaps and repeats can be seen. The
  line under the video gives the frame number, its timestamp and the step
  from the frame before.
- **Nothing is corrected.** A frame's time is its `.vidt` timestamp; a
  sample's time is its own time in the APDM file. An offset between a
  landing in the video and in the plot is what the page is for.
- **Reading.** Opening the page reads nothing from the RDM. A jump is read
  when first asked for, the video and the sensor file at the same time
  (a minute or two over the VPN), and kept in `cycles/<name>/jumps/<Pxx>/`
  on this computer: `<video>.mp4` (every frame kept, a key frame every 10
  frames) and `<video>.json.gz` (frame timestamps, and every sensor's
  samples from `margin_seconds` before the first frame to `margin_seconds`
  after the last). The page says if the copy's frame count differs from
  the number of timestamps.
- **Found while building (2026-12-16).** One participant's videos had been
  moved on the RDM into a session subfolder since the check read them. The
  page says so for such a video and reads nothing. Reading videos in
  session subfolders is still not built.
- **Not built.** Marking a landing in the video and in the sensor data,
  and working out an offset. The page only shows.
