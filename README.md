# UQ Parkour Annotator

A small local web app for labelling functional upper-limb use in the UQ Parkour
study videos. It draws random 1-second windows from a participant's videos,
cuts them into short clips, and shows them one at a time to a rater, who
gives each clip two FAABOS categories: one for the participant's right arm
and one for their left.

Everything runs on the rater's own computer. Clips and finished ratings are
shared between raters through the study's own research data storage (the
RDM), and nowhere else.

**Status: under construction.** The first-time setup, data summary, clip
generation, sharing through the RDM, sign-in and annotation work. The way
clips and ratings are shared is a temporary arrangement for one paper (see
"ICORR" in `PLAN.md`). `PLAN.md` has the
design, the decisions made, and the build order. How clips are
chosen, and what to keep in mind when interpreting the results, is explained
in the app itself, under **Docs**. That is the only copy.

## What you need

- 64-bit Windows.
- An internet connection the first time, so that `run.bat` can download
  what the app needs (about 300 MB). Nothing has to be installed by hand.
- Access to the source videos: the study's RDM storage mapped as a drive
  (connect to the UQ VPN first if you are off campus), or a local copy.

## Two kinds of user

- **Annotators** label clips. They start the app with `run.bat`. They can
  fetch the shared clips, label them and upload their labels, and nothing
  else.
- **The admin** (the study team) prepares the data: reads the videos, checks
  them, generates the clips and shares them on the RDM. The admin starts the
  app with `admin.bat` and does not label. `admin.bat` adds the line
  `role = "admin"` to `local.toml` and then does what `run.bat` does. Delete
  that line to make the computer an annotator's again.

## Starting the app

**Double-click `run.bat`** (the admin: `admin.bat`).

- The first time, it downloads what the app needs into a folder named
  `.runtime` next to it: a small tool called uv, then Python and the
  packages. This takes a minute or two. Nothing is installed anywhere else
  on the computer, so deleting the app's folder removes everything.
- It then starts the app and opens it in your browser. Later starts take a
  few seconds.
- **Leave the black window open while you work. Close it to stop the app.**
- If you double-click `run.bat` while the app is already running, it just
  opens the app in your browser.
- Only one copy of the app runs at a time. If a copy in a different folder
  is running, `run.bat` shows that folder and asks whether to close it and
  start this one. Answer N and nothing changes. Labels are saved at every
  Next, so closing a copy loses none.
- If some other program is using the app's address, `run.bat` names the
  program and stops. Close that program and try again.

Developers who have [uv](https://docs.astral.sh/uv/) can start it from a
terminal instead: `uv run python app.py`, then open `http://127.0.0.1:5000`.

The first time, the app asks one question: **where is the study folder?**
Connect to the VPN if you are off campus, make sure the RDM is open as a
drive, and paste the path of the study folder. The app remembers it in a file
named `local.toml`, next to `app.py`.

What happens next, for an annotator:

- **Clips are already on this computer:** it goes to labelling.
- **Clips for the participant are on the RDM:** it copies them to this
  computer, showing progress, and then goes to labelling.
- **Neither:** it says that nothing is ready to annotate yet. Wait until
  the study team says the clips are shared.

For the admin, the app opens on **Participants**: a table with one row for
each participant folder in the study folder, showing where each stands in
the current cycle: whether its videos can be read, whether it has been
checked, and its clean-up, clips, sharing and ratings (all "Not yet" for
now). Below it, **The earlier set** lists what was made before the four
steps existed, which is what annotators are labelling; it is kept as it is.
Above the table are the four steps every participant's data goes through,
in order and for all participants together: **complete check, clean-up,
admin approval, clip generation**. A step cannot start before the one
before it is finished. Clean-up and approval are not built yet, so for now
clips cannot be generated: the "Generate clips" button is off and says why.

"View", in the earlier set, shows what was made for that participant: its
clips, or its data summary. It starts nothing: videos are read by the data check ("Check"), not
by opening a participant. Building the table means
asking the RDM about every participant, which can take a minute, so the
answer is saved; "Look again" asks afresh. Clicking the app's name in the
title bar comes back to this table.

If the study folder cannot be reached, the app says so and waits for you to
connect. It changes nothing.

For developers: while testing, add `clip_limit = 25` to `local.toml`. The app
then works with only the first 25 clips, which matters because cutting clips
from the RDM over the VPN can take half a minute each. The full list is still
drawn and saved; remove the line to cut the rest. Clips cannot be uploaded to
the RDM while this setting is on.

## What the app does today

Steps 1 to 3 are the admin's. Steps 4 and 5 are the annotator's.

1. **Reads the videos, once.** The data check ("Check" on the Participants
   page) reads the frame timestamps of every video of every participant.
   It can be stopped at any time with "Stop the check" and continued
   later; the participants already done are kept.
   From the RDM this takes one to two minutes for each participant. The
   result is saved, so later starts of the app do not read the videos
   again. The data summary says when they were read. They are read again
   only by a new check with "Read everything again" ticked.
2. **Shows the data summary**: number of videos, recorded time, frame rate, a
   timeline of task and unlabelled video, problems found in the files, gaps,
   and the list of tasks.
3. **Generates the clips**, once the check, clean-up and admin approval are
   done (for now this step is locked: see "Participants" above).
   "Generate clips" chooses random,
   non-overlapping 1 s windows, 70% of them from task video and 30% from
   unlabelled video, and cuts each into an MP4 clip, showing
   progress. If the app is closed part-way, it carries on from the first
   missing clip next time. How many clips, how long they are and the share
   from task video are set in `study.toml` (`n_segments`, `window_seconds`,
   `task_share`); the number is kept low while the app is being tested.
   When all clips are cut, the page lists every clip
   with its start time and says that no two clips share a frame.

   Not every window can be chosen. The recorder sometimes stamped frames
   late, which shows in the timestamps as a pause followed by repeated
   values. A window containing a repeated timestamp, or a step of more than
   0.1 s between frames, is never sampled, so that every clip's times can be
   trusted when clips are later lined up with sensor data. The summary page
   says what share of windows this leaves out.

4. **Asks who you are**, once the clips are ready and not before, and
   remembers it on this computer.
5. **Shows the clips one at a time for labelling**, in an order that is
   shuffled differently for each rater.

## Sharing clips and ratings through the RDM

Every rater labels the same clips. They are shared through one folder inside
the study folder on the RDM (its name is set in `study.toml`):

```
ICORR27 Annotate/
    clips/Pxx/Pxx_clips.zip      the clips, the list of clips, the settings,
                                 and the saved reading of the videos
    ratings/Pxx_<rater>_annotations_<date-time>.csv
```

- **Uploading clips.** After generating clips, the page shows an "Upload to
  RDM" button if the RDM has no clips for that participant yet. Clips already
  on the RDM are never replaced.
- **Getting clips.** A rater's app fetches the zip by itself on first start.
- **Ratings.** When a rater has labelled every clip, the app copies their
  label file to `ratings`, with the date and time in the name. Nothing is
  pressed. An earlier upload is never replaced; the most recent file for a
  rater is the one that counts, and the app says when an earlier one exists.
- **Names.** The sign-in page says, as you type, if a name is already used by
  another rater. If two raters still end up with the same name, the app adds
  a three-digit number at upload and tells the rater. **Do all your labelling
  on one computer:** the app recognises a rater by the computer they use.
- **If the RDM cannot be reached,** the app says so and tries again the next
  time the page is opened. Labels stay safe on the rater's computer.

## Labelling clips

Each clip plays in a loop, and you give it **two labels: one for the
participant's right arm and one for their left arm.** The five labels,
numbered 1 to 5, appear twice, on either side of the clip.

- **Right and left mean the participant's own arms.** You are looking at the
  participant, so when they face you their right arm is on the left of the
  picture. That is why the right arm's labels are on the left. When they
  turn away, the arms swap sides on the screen: follow the body, not the
  side of the screen.
- **First choose the arm:** press **A** or **R** for the right arm, **F** or
  **L** for the left arm. That arm's labels come on. A and F are next to the
  number keys, so one hand can do everything.
- **Then give the label:** press **1 to 5**, or click one of that arm's
  labels.
- Labels are off until their arm is chosen. A click or a number before that
  does nothing, on purpose, so that a slip of the hand is not saved.
- Choosing a label only marks it. The clip stays on screen showing both
  choices. If you pressed the wrong one, just choose again.
- **To save and move on, press the right arrow key or the Next button.**
  This works only when both arms have a label. Nothing is saved until you
  do this; it is a separate step on purpose, so that a slip of the hand can
  be put right first.
- **The left arrow key, or Previous,** shows the clip before, with the
  labels you saved for it. Labels you had marked but not yet saved with
  Next are dropped.
- You can stop at any time. The app carries on from the first clip that has
  not been saved. If you stop with a clip marked but not saved, you will
  label that one clip again.

When every clip is labelled, the app shows how many clips got each label on
each arm, and where your file is.

## Finding your way around

The title bar has two links: the summary for your role, and Docs.

- **Participants** (admin only): the table of all participants. Each
  participant's data summary and clips are reached from its row.
- **Annotation summary** (annotators only): how many clips you have labelled, the count of
  each label for each arm, and where your file is. The button to start or continue
  annotating appears here once the clips are on this computer.
- **Docs**: how the method works and what to watch for. A contents page
  lists the pages in reading order: how clips are made, four pages on the
  late timestamps (the problem, what this participant's timestamps show, the
  rule the app uses with the points for and against it, and what is still
  open), and what to keep in mind when reading the results. Each page lists
  its sections on the left and links to the previous and next page at the
  top and bottom. Diagrams marked "Made-up example" are illustrations;
  charts marked "Measured" are drawn from the participant's own timestamp
  files. The docs change nothing about which clips are chosen.

There are no links for generating clips or annotating. Clicking the app's
name opens whichever of those the app is ready for.

## Which participants are listed

A participant is a folder named `P` plus digits in the source folder, with its
videos directly in a `Video` folder. Participants whose `Video` folder is
split into session subfolders are not offered for now.

## Where things are stored

```
<source>/Pxx/Video/*.avi, *.vidt, experiment_details.json     source videos (read only)

data4annotation/<subject>/
    recording.json.gz       what was read from the source videos, and when
    segments.csv            the sampled windows
    design.toml             copy of the settings they were drawn with
    clips/seg_0001.mp4 ...  the 1 s clips
    generation_time.json    time spent generating so far, over every run
    <subject>_<rater>_annotations.csv                 labels in progress (no date)
    <subject>_<rater>_annotations_<date-time>.csv     saved labels; same name on the RDM
    ratings_uploaded.json   what was last uploaded to the shared folder

data4annotation/Annotation-Parkour/      everything the cycles make (see below)
```

**Cycles.** One pass through the four steps, for all participants, is a
cycle. The current cycle is `name` under `[cycle]` in `study.toml`, and the
Participants page shows it. Everything the cycles make is kept in one folder,
"Annotation-Parkour" (also set there), which exists twice with the same
layout: on this computer in `data4annotation/`, and on the RDM inside the
study folder. It is separate from "ICORR27 Annotate", which holds the earlier
set and is left as it is.

```
Annotation-Parkour/
    cycles.csv                 the history of cycles
    cycle-archive/             zips of archived cycles
    cycles/<name>/             one folder for each cycle
        checks/<date-time>/    the data checks
        readings/<Pxx>/        the timestamps read from each participant's videos
        jumps/<Pxx>/           the jump videos and their sensor data, kept for the jump page
        clips/, ratings/       the clips and the annotators' results (not built yet)
```

- **The two copies are kept in step, both ways.** A file that one side
  lacks is copied to it; if a file differs, the one changed more recently
  wins; nothing is deleted. This happens as a data check runs, and on "Sync
  now" on the Cycle history page. Clips are left out of it.
- **A cycle can hold several data checks.** Each has its own dated folder
  and none replaces another; only the most recent complete one counts.
- **The current check** is the most recent one. The Participants page names
  it, by the date and time it started, under the name of the cycle. Each
  participant it has finished has a "Details" link, which opens that
  participant's detailed summary: every video in a table, with the plots.
  Only the current check's summaries are offered.
- **One admin at a time.** While an admin runs a check or archives a cycle,
  a lock on the RDM carries their name. Another admin's app says who is at
  work and changes nothing. A lock left behind by a closed app can be taken
  over after a few minutes, on purpose. The app asks for the admin's name
  once, the first time.
- **To start a new cycle,** change `name` in `study.toml` to a name not used
  before.
- **Returning to a name used before starts that cycle afresh.** What it
  held is archived first. The app asks you to confirm, in case the name was
  typed by mistake.
- **Jump videos and sensors.** Once the check has finished a participant,
  the Participants page links to a page that plays the jump at the start
  or the end of the session with one sensor's data under it. Choose the
  participant, the jump, the sensor and the signal; play at normal or
  slower speed, or step one frame at a time. The middle of the plot is the
  timestamp of the frame on screen, and nothing is corrected. The first
  time a jump is opened it is read from the study folder, which takes a
  minute or two over the VPN; after that it opens at once.
- **Archiving a cycle that is not current.** On the Cycle history page,
  "Archive…" beside a cycle, after you type its name.
- **Nothing is thrown away.** An archive is one zip in `cycle-archive`,
  named with the cycle and the date and time
  (`final_20261215-141500.zip`). The cycle's folder is emptied, here and on
  the RDM, only after the zip has been read back from the RDM and found
  whole.
- **Clips are not put in the zip.** The list of clips is, with each clip's
  frame numbers and timestamps, so the clips can be cut again.
- Every change of cycle and every archiving is a row in `cycles.csv`, with
  the admin, the computer and the zip's name. The **Cycle history** page
  shows it.
- To get something back, unzip the archive into `Annotation-Parkour`. The
  earlier set is never archived or removed this way.

A label file has exactly one row per clip: `segment_id`, `right_label`,
`left_label`, `rater`, `annotated_at`. If you change a clip's labels, its
row is rewritten.

The file name tells you where things stand:

- `Pxx_<rater>_annotations.csv`, with **no date**, is work in progress. It
  holds changes that have not been saved yet.
- `Pxx_<rater>_annotations_<date-time>.csv` is a **save**. It is made when
  every clip is labelled and you reach the finished page, and a copy with
  the **same name** goes to the RDM. If you later change a label, a new
  dated file is made at the next save; the earlier one is kept as it was.

To label the same clips again from the start, stop the app and run
`uv run python reset.py --ratings`. The label files are moved to
`data4annotation/_archive`, not deleted, and the clips are kept.

`data4annotation/` and `local.toml` are never committed to git.

`segments.csv` has one row per clip: `segment_id`, `video_file`,
`start_frame`, `end_frame` (inclusive), `start_time`, `end_time` (timestamps
of the first and last frame, local time), and `task` (empty for unlabelled
video).

## Starting afresh

To throw away a participant's clips and begin again (for example after the
software or `study.toml` has changed), stop the app and run:

```
uv run python reset.py
```

It lists what it will do and asks you to type the participant's name before
doing anything.

- The clips, `segments.csv` and `design.toml` are deleted, with the two
  small notes that go with them (time spent generating, and what was last
  uploaded).
- Annotation files are **not** deleted. They are moved to
  `data4annotation/_archive/`, in a folder named with the date and time.
- What was read from the source videos is kept, so the data summary does
  not have to be read again. Add `--recording` to clear that too.
- Your rater name is kept. Add `--rater` to be asked for it again; that
  also forgets the name your ratings were uploaded under.
- `uv run python reset.py Pxx` resets another participant's folder.

## A report on a participant's videos

To see what the timestamps of every video show, run:

```
uv run python report.py
```

It writes two files to `data4annotation/<participant>/report/`:

- `videos.csv`: one row for each video.
- `videos.html`: the same as a table, with a frame-rate plot for each video.
  Double-click it to open it. It needs neither the app nor the internet.

For each video it lines up three times: the last timestamp of the video
before it, the time in this video's file name, and the timestamp of this
video's first frame. It then works out the frame rate from the timestamps.

Example. A video's first 90 frames take 3 s to film at 30 frames a second.
If their timestamps span only 2.5 s, the report shows a surplus of 500 ms at
the start: frames were saved faster than the camera films.

It reads the timestamps saved on this computer, so it takes seconds. Nothing
is changed, here or in the study folder. `uv run python report.py Pxx`
reports on another participant; if that participant's videos have not been
read before, they are read from the study folder first, which is slow.

## The presentation

Slides on the problems found in the data are in the app: open **Docs** and
look under "Presentation". They are one file,
`static/slides/data-problems.html`, which can also be copied anywhere and
opened with a double-click. Use the arrow keys to move through the slides.

To make the slides again after the data or the wording has changed:

```
uv run python slides.py
```

This needs [Quarto](https://quarto.org) on the computer that makes them.
Raters do not need it.

- The wording is in `presentation/data-problems.qmd`. Edit that file to
  change what a slide says.
- The numbers are not in that file. Each is written as
  `{{< var name >}}`, and `slides.py` fills it in from the report on the
  videos. So a number on a slide is never typed by hand.

## Settings

`study.toml` holds the study design: the category labels, the number of
clips, the share taken from task video, the clip length, the sampling
method and its random seed, the timestamp rule, and the clip quality. It
also names the shared folder on the RDM, which is not part of the design. Every rater must use the same `study.toml`. If it changes after
clips have been generated, the app stops and says what differs, because old
and new clips must not be mixed. Run `reset.py` (above) to clear the old ones.

## For developers

- Run everything through `uv`: `uv run python app.py`.
- While changing the app, start it with `uv run python app.py --dev`. The
  open page then reloads by itself whenever a template, the stylesheet, the
  script, `study.toml` or the Python code is saved. The server restarts on
  a change to the code, which stops any clip generation in progress (it
  resumes when the page is opened again). Raters do not use `--dev`.
- Tests: `uv run python -m unittest discover -s tests -t .`
- Code layout and conventions: `PLAN.md` section 7 and `CLAUDE.md`.
