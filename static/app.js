// UQ Parkour Annotator: small page behaviours. No framework.

// Timeline: name the stretch under the pointer in the line below the strip.
(function () {
  const strip = document.getElementById("timeline");
  const readout = document.getElementById("timeline-readout");
  if (!strip || !readout) return;

  const show = (span) => {
    readout.textContent = span
      ? `${span.dataset.label} · ${span.dataset.length}`
      : readout.dataset.idle;
    readout.classList.toggle("live", Boolean(span));
  };

  strip.addEventListener("pointermove", (e) => show(e.target.closest(".span")));
  strip.addEventListener("pointerleave", () => show(null));
})();

// Charts: show the note of the mark under the pointer in the line below the
// chart. A chart is any element followed by a .readout line; marks carry
// their note in data-tip.
document.querySelectorAll(".readout").forEach((readout) => {
  const chart = readout.closest("figure");
  if (!chart) return;
  const show = (mark) => {
    readout.textContent = mark ? mark.dataset.tip : readout.dataset.idle;
    readout.classList.toggle("live", Boolean(mark));
  };
  chart.addEventListener("pointermove", (e) => show(e.target.closest("[data-tip]")));
  chart.addEventListener("pointerleave", () => show(null));
});

// Docs pages: list the page's sections in the side column, and mark the one
// being read while the page scrolls.
(function () {
  const list = document.getElementById("doc-sections");
  const main = document.getElementById("doc-main");
  if (!list || !main) return;

  const links = [...main.querySelectorAll("h2")].map((heading, i) => {
    heading.id = heading.id || `section-${i + 1}`;
    const link = document.createElement("a");
    link.href = `#${heading.id}`;
    link.textContent = heading.textContent;
    list.append(link);
    return { heading, link };
  });

  const mark = () => {
    // The section being read is the last heading above the upper part of the window.
    let current = links[0];
    for (const entry of links) {
      if (entry.heading.getBoundingClientRect().top < 140) current = entry;
    }
    links.forEach((entry) => entry.link.classList.toggle("here", entry === current));
  };
  document.addEventListener("scroll", mark, { passive: true });
  mark();
})();

// Progress bar (reading videos, cutting clips): ask the server how far the
// job has got and redraw the bar and the status line in place, until the job
// is done or has failed. A bar marked data-reload-when-done reloads the page
// at the end, to show what the finished job produced.
(function () {
  const bar = document.getElementById("progress");
  if (!bar) return;
  const POLL_MS = 600;
  const set = (id, change) => {           // some pages lack some of the parts
    const element = document.getElementById(id);
    if (element) change(element);
  };

  // Clip cutting only: one bar splitting the clips cut so far into task
  // video and unlabelled video, with a mark at the planned split.
  const drawMix = (p) => {
    const mix = document.getElementById("mix");
    if (!mix || !p.total || p.task_total === undefined) return;
    mix.hidden = false;
    const task = p.task_done, unlabelled = p.done - p.task_done;
    const percent = (part, whole) => (whole ? `${Math.round((100 * part) / whole)}%` : "");
    const part = (id, count) => set(id, (e) => {
      e.hidden = !count;
      e.style.flex = `${count} 1 0`;      // widths in proportion to the counts
    });
    part("mix-task", task);
    part("mix-unlabelled", unlabelled);
    set("mix-task-count", (e) => (e.textContent = task));
    set("mix-unlabelled-count", (e) => (e.textContent = unlabelled));
    set("mix-task-share", (e) => (e.textContent = percent(task, p.done)));
    set("mix-unlabelled-share", (e) => (e.textContent = percent(unlabelled, p.done)));

    const planned = percent(p.task_total, p.total);
    set("mix-target", (e) => (e.style.left = `${(100 * p.task_total) / p.total}%`));
    set("mix-target-label", (e) => (e.textContent = `planned ${planned}`));
    set("mix-bar", (e) => e.setAttribute("aria-label",
      `${task} clips from task video and ${unlabelled} from unlabelled video so far. ` +
      `Planned: ${planned} from task video.`));
  };

  const draw = (p) => {
    const share = p.total ? (100 * p.done) / p.total : 0;
    bar.setAttribute("aria-valuemax", p.total);
    bar.setAttribute("aria-valuenow", p.done);
    set("progress-fill", (e) => (e.style.width = `${share}%`));
    set("progress-count", (e) => (e.textContent = p.total
      ? `${p.done} of ${p.total}${p.unit ? " " + p.unit : ""} · ${Math.floor(share)}%`
      : "Preparing"));
    set("clip-total", (e) => p.total && (e.textContent = p.total));
    drawMix(p);
    set("progress-message", (e) => (e.textContent = p.message || "Starting…"));
    set("progress-error", (e) => { e.textContent = p.error; e.hidden = !p.error; });
    set("progress-help", (e) => (e.hidden = p.state === "done"));
    alive(p.state === "running", p.slow ? p.step_seconds : null);
    set("progress-time", (e) => (e.textContent = timeSpent(p)));
  };

  // "12 min 40 s", "1 h 52 min": a length of time in plain words.
  const length = (seconds) => {
    if (seconds < 60) return `${seconds} s`;
    const minutes = Math.floor(seconds / 60);
    if (minutes < 60) return `${minutes} min ${String(seconds % 60).padStart(2, "0")} s`;
    return `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")} min`;
  };

  // Clip cutting only: time spent in all, over every run, and a rough guess
  // of the time left. Both are worked out by the app.
  const timeSpent = (p) => {
    if (p.elapsed_seconds === undefined || !p.elapsed_seconds) return "";
    if (p.state === "done") return `· took ${length(p.elapsed_seconds)} in all`;
    let text = `· ${length(p.elapsed_seconds)} so far`;
    if (p.left_seconds !== null && p.left_seconds !== undefined) {
      text += p.left_seconds < 60
        ? " · less than a minute left"
        : ` · about ${length(60 * Math.round(p.left_seconds / 60)).replace(" 00 s", "")} left`;
    }
    return text;
  };

  // Signs of life: a pulsing dot while the app reports it is working. It is
  // shown only straight after the app has answered, so it cannot keep going
  // by itself if the app has stopped. (The time beside the heading ticks too.)
  // The status line stays quiet about the current clip unless the app says
  // that clip is slow; then it gives the time spent on it.
  const alive = (working, slowSeconds) => {
    set("progress-pulse", (e) => (e.hidden = !working));
    set("progress-seconds", (e) => (e.textContent = working && slowSeconds
      ? ` · this one is slow, ${length(slowSeconds)} so far`
      : ""));
  };

  const poll = async () => {
    let progress;
    try {
      progress = await (await fetch(bar.dataset.statusUrl, { cache: "no-store" })).json();
    } catch {
      alive(false);
      set("progress-message", (e) => (e.textContent = "Lost contact with the app. Is it still running?"));
      return setTimeout(poll, 3 * POLL_MS);
    }
    draw(progress);
    if (progress.state === "running") return setTimeout(poll, POLL_MS);
    if (progress.state === "done" && "reloadWhenDone" in bar.dataset) location.reload();
  };

  poll();
})();

// Sign-in: as a name is typed, ask the app whether it is free, and say so in
// the line under the box. While the name is taken or unusable, Start is off.
// (The app checks again when the form is sent, so this is a convenience.)
(function () {
  const form = document.getElementById("signin");
  if (!form) return;
  const box = document.getElementById("name");
  const line = document.getElementById("name-verdict");
  const start = document.getElementById("signin-start");
  let waiting = null, asked = 0;

  const show = (verdict) => {
    const bad = verdict === "taken" || verdict === "empty";
    line.textContent = verdict ? line.dataset[verdict] : "";
    line.classList.toggle("field-error", bad);
    box.setAttribute("aria-invalid", bad);
    start.disabled = bad;
  };

  const check = async () => {
    const mine = ++asked;                 // ignore answers to earlier typing
    if (!box.value.trim()) return show(null);
    try {
      const url = `${form.dataset.checkUrl}?name=${encodeURIComponent(box.value)}`;
      const answer = await (await fetch(url, { cache: "no-store" })).json();
      if (mine === asked) show(answer.verdict);
    } catch {
      if (mine === asked) show("unchecked");
    }
  };

  box.addEventListener("input", () => {
    start.disabled = true;                // until this name has been checked
    line.textContent = "Checking…";
    line.classList.remove("field-error");
    clearTimeout(waiting);
    waiting = setTimeout(check, 400);     // wait for a pause in the typing
  });
  if (box.value.trim()) check();
})();

// Annotation: each clip gets a label for each arm. A key chooses an arm (the
// keys are listed on each arm, in data-keys: A or R for right, F or L for
// left); only then do that arm's labels work, by pressing 1 to 5 or by
// clicking. The other arm's labels, and both arms' before a choice is made,
// are off, so a stray click or number never becomes a label.
// Choosing a label saves nothing: the clip stays on screen showing both
// choices, and a wrong press can be put right. Moving on is the deliberate
// step that saves: the Next button or the right arrow sends both labels
// together, and only when both arms have one. The left arrow goes back one
// clip; choices not yet saved with Next are dropped.
(function () {
  const page = document.getElementById("annotate");
  if (!page) return;
  const form = document.getElementById("annotate-form");
  const hint = document.getElementById("annotate-hint");
  const next = document.getElementById("annotate-next");
  const arms = [...page.querySelectorAll(".arm")];
  const byName = new Map(arms.map((arm) => [arm.dataset.arm, arm]));
  // Which arm each key chooses, e.g. a -> right, r -> right, f -> left, l -> left.
  const armOfKey = new Map(arms.flatMap((arm) =>
    arm.dataset.keys.split(" ").map((key) => [key, arm.dataset.arm])));
  const picked = (arm) => arm.querySelector(".label-chosen")?.dataset.key ?? "";
  const saved = new Map(arms.map((arm) => [arm.dataset.arm, picked(arm)]));   // as the page arrived
  let chosen = null;                  // the arm that number keys go to
  let sent = false;

  const done = () => arms.every(picked);
  const changed = () => arms.some((arm) => picked(arm) !== saved.get(arm.dataset.arm));
  const say = (what, warn = false) => {
    hint.textContent = hint.dataset[what];
    hint.classList.toggle("refused", warn);
  };
  const rest = () => say(!done() ? chosen || "idle" : changed() ? "done" : "saved");

  const choose = (name) => {
    chosen = name;
    arms.forEach((arm) => {
      const on = arm.dataset.arm === name;
      arm.classList.toggle("arm-active", on);
      arm.querySelectorAll(".label").forEach((button) => (button.disabled = !on));
    });
    rest();
  };

  const pick = (name, key) => {       // mark this arm's label; nothing is saved yet
    byName.get(name).querySelectorAll(".label").forEach((button) =>
      button.classList.toggle("label-chosen", button.dataset.key === key));
    next.classList.toggle("button-off", !done());
    rest();
  };

  const moveOn = () => {
    if (!done()) return say("notDone", true);
    if (sent) return;
    sent = true;
    say("moving");                    // answer the press at once, before the next page arrives
    next.classList.add("button-busy");
    if (!changed()) return (location.href = page.dataset.next);    // nothing new to save
    arms.forEach((arm) => (form.elements[arm.dataset.arm].value = picked(arm)));
    form.submit();
  };

  arms.forEach((arm) => {
    // A click on a label counts only for the arm chosen with its key. A click
    // on an arm that is off (its buttons are disabled) just says what to do.
    arm.querySelectorAll(".label").forEach((button) =>
      button.addEventListener("click", () => {
        if (chosen === arm.dataset.arm) pick(chosen, button.dataset.key);
      }));
    arm.addEventListener("pointerdown", () => {
      if (chosen !== arm.dataset.arm) say("noArm", true);
    });
  });
  next.addEventListener("click", (event) => { event.preventDefault(); moveOn(); });

  document.addEventListener("keydown", (event) => {
    if (event.repeat || event.ctrlKey || event.altKey || event.metaKey) return;
    const key = event.key.toLowerCase();
    if (armOfKey.has(key)) {
      choose(armOfKey.get(key));
    } else if (/^[0-9]$/.test(key)) {
      const arm = chosen && byName.get(chosen);
      if (!arm) return say("noArm", true);
      if (arm.querySelector(`.label[data-key="${key}"]`)) pick(chosen, key);
    } else if (key === "arrowright") {
      event.preventDefault();
      moveOn();
    } else if (key === "arrowleft" && page.dataset.previous) {
      event.preventDefault();
      location.href = page.dataset.previous;
    }
  });

  rest();
})();

// Finished page: the labels are uploaded to the RDM in the background, so the
// page shows at once. Ask for the outcome until it is in, then show it in
// place of the "uploading" note.
(function () {
  const box = document.getElementById("upload-outcome");
  if (!box) return;
  const ask = async () => {
    try {
      const answer = await fetch(box.dataset.outcomeUrl, { cache: "no-store" });
      if (answer.status === 200) return (box.innerHTML = await answer.text());
    } catch {
      // The app did not answer: keep the note and ask again.
    }
    setTimeout(ask, 800);
  };
  ask();
})();

// Slow forms: a submit button with data-busy shows a spinner and that text
// once its form is sent, and cannot be pressed twice, until the next page
// arrives. A .busy-note in the same form is shown as well.
document.querySelectorAll("button[data-busy]").forEach((button) => {
  const form = button.form;
  if (!form) return;
  const idle = button.textContent;
  const note = form.querySelector(".busy-note");
  const set = (busy) => {
    // Beside other things (data-busy-fixed: a row of buttons, a table cell)
    // it keeps its exact size, so nothing around it moves. A small button
    // gives an empty data-busy and shows only the spinner.
    if ("busyFixed" in button.dataset) {
      button.style.width = busy ? `${button.offsetWidth}px` : "";
      button.style.height = busy ? `${button.offsetHeight}px` : "";
    }
    button.classList.toggle("busy", busy);
    button.textContent = busy ? button.dataset.busy : idle;
    button.setAttribute("aria-busy", busy);
    if (note) note.hidden = !busy;
    // Disable after the form has gone, or the browser would not send it.
    setTimeout(() => (button.disabled = busy), 0);
  };
  form.addEventListener("submit", () => set(true));
  // Coming back with the Back button shows the page as it was left.
  window.addEventListener("pageshow", (e) => e.persisted && set(false));
});

// Developer mode (app started with --dev): reload this page when any of the
// app's files change. The server restarts on a change to the code, so a
// failed request just means "ask again in a moment".
(function () {
  const url = document.body.dataset.devStampUrl;
  if (!url) return;
  let seen = null;
  const ask = async () => {
    try {
      const { stamp } = await (await fetch(url, { cache: "no-store" })).json();
      if (seen !== null && stamp !== seen) return location.reload();
      seen = stamp;
    } catch { /* the server is restarting */ }
    setTimeout(ask, 1000);
  };
  ask();
})();

// Data check: while a check runs, add each new line of its log as it is
// written and keep the last line in view (unless the admin has scrolled up
// to read). When the check ends, reload once to show the results.
(() => {
  const log = document.getElementById("check-log");
  if (!log || !log.dataset.statusUrl) return;
  let next = Number(log.dataset.next);
  log.scrollTop = log.scrollHeight;
  const ask = async () => {
    let told;
    try {
      told = await (await fetch(`${log.dataset.statusUrl}?from=${next}`, { cache: "no-store" })).json();
    } catch {
      return setTimeout(ask, 3000);       // the app is not answering: keep trying, more slowly
    }
    if (told.lines.length) {
      const atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 40;
      log.append(told.lines.join("\n") + "\n");
      next = told.next;
      if (atEnd) log.scrollTop = log.scrollHeight;
    }
    const done = document.getElementById("check-done");
    if (done) done.textContent = told.done;
    const state = document.getElementById("check-state");
    if (state && told.running) state.textContent = told.stopping ? "Stopping" : "Running";
    if (!told.running) return location.reload();
    setTimeout(ask, 1000);
  };
  ask();
})();

// A choice that is an address: go there when it is picked.
document.querySelectorAll("select[data-go]").forEach((select) => {
  select.addEventListener("change", () => { location.href = select.value; });
});

// Jump page: play a jump video with one sensor's data under it. The middle
// of the plot is the timestamp of the frame on screen. Times are used as
// recorded: a frame's own timestamp, a sample's own time. Nothing is shifted.
(function () {
  const root = document.getElementById("jump-player");
  if (!root) return;
  const $ = (id) => document.getElementById(id);
  const status = $("jump-status"), stage = root.querySelector(".jump-stage");
  const video = $("jump-video"), canvas = $("jump-plot"), seek = $("jump-seek");
  const COLOURS = ["#51247a", "#c0480a", "#1b7a8c"];           // x, y, z
  const NAMES = { acc: "Accelerometer", gyro: "Gyroscope" };
  const plotSeconds = parseFloat(root.dataset.plotSeconds);
  const half = plotSeconds * 1e6 / 2;                          // microseconds on each side of the middle
  const kept = (key, fallback) => { try { return localStorage.getItem(key) || fallback; } catch (e) { return fallback; } };
  const keep = (key, value) => { try { localStorage.setItem(key, value); } catch (e) { /* not kept */ } };
  let data = null, sensor = null, signal = kept("jump-signal", "acc"), frame = 0, count = 0, fps = 30;
  const limits = {};                                           // upright limits, by sensor and signal

  const say = (words, bad) => {
    status.textContent = words;
    status.hidden = !words;
    status.classList.toggle("jump-status-bad", Boolean(bad));
  };

  async function begin() {
    try {
      if (root.dataset.ready !== "yes") {                      // read once from the study folder, then kept
        const line = $("jump-progress");                       // one line that says what is being read now
        const ask = setInterval(async () => {
          try {
            const now = await (await fetch(root.dataset.status, { cache: "no-store" })).json();
            if (now.words) { line.textContent = `${now.words}  ·  ${now.seconds} s so far`; line.hidden = false; }
          } catch (e) { /* the next ask will do */ }
        }, 1000);
        let answer;
        try { answer = await (await fetch(root.dataset.prepare, { method: "POST" })).json(); }
        finally { clearInterval(ask); line.hidden = true; }
        if (!answer.ok) return say(answer.error, true);
      }
      data = await (await fetch(root.dataset.data, { cache: "no-store" })).json();
    } catch (e) {
      return say("This jump could not be loaded. Reload the page to try again.", true);
    }
    count = data.frames.length;
    fps = data.frame_rate;
    seek.max = count - 1;
    const list = $("jump-sensor"), wanted = kept("jump-sensor", "Lumbar");
    data.sensors.forEach((s, k) => list.add(new Option(s.label, k, false, s.label === wanted)));
    sensor = data.sensors[list.value];
    $("jump-signal").value = signal;
    $("jump-speed").value = kept("jump-speed", "0.25");
    // "?frame=120" in the address opens the page on that frame.
    const first = parseInt(new URLSearchParams(location.search).get("frame"), 10) || 0;
    video.src = root.dataset.video;
    video.addEventListener("loadedmetadata", () => { video.playbackRate = parseFloat($("jump-speed").value); go(first); }, { once: true });
    say("");
    stage.hidden = false;
    note();
    show(first);
    follow();
  }

  // ---- which frame is on screen ----

  function show(i) {
    frame = Math.max(0, Math.min(count - 1, i));
    seek.value = frame;
    const t = data.frames[frame], step = frame ? t - data.frames[frame - 1] : null;
    const at = new Date((data.base + t) / 1000 + parseFloat(root.dataset.utcOffsetHours) * 3600e3);
    const two = (n) => String(n).padStart(2, "0");
    const clock = `${two(at.getUTCHours())}:${two(at.getUTCMinutes())}:${two(at.getUTCSeconds())}.${String(at.getUTCMilliseconds()).padStart(3, "0")}`;
    const stepWords = step === null ? "" : step === 0 ? " · same timestamp as the frame before"
      : ` · ${(step / 1000).toFixed(1)} ms after the frame before`;
    $("jump-readout").textContent =
      `Frame ${frame} of ${count - 1} · timestamp ${clock} · ${(t / 1000).toFixed(0)} ms after frame 0${stepWords}`;
    draw();
  }

  function go(i) {                                             // to one frame, exactly: the middle of its time on screen
    video.pause();
    i = Math.max(0, Math.min(count - 1, i));
    video.currentTime = (i + 0.5) / fps;
    show(i);
  }

  function follow() {                                          // keep `frame` equal to the frame the video shows
    if (video.requestVideoFrameCallback) {
      const seen = (now, shown) => { show(Math.round(shown.mediaTime * fps)); video.requestVideoFrameCallback(seen); };
      video.requestVideoFrameCallback(seen);
    } else {
      const look = () => { if (!video.paused) show(Math.floor(video.currentTime * fps + 0.001)); requestAnimationFrame(look); };
      requestAnimationFrame(look);
    }
  }

  // ---- the plot ----

  const firstAtOrAfter = (times, value) => {                   // binary search in a sorted list
    let low = 0, high = times.length;
    while (low < high) { const mid = (low + high) >> 1; if (times[mid] < value) low = mid + 1; else high = mid; }
    return low;
  };

  function limitsOf() {                                        // fixed for the whole jump, so the scale never moves
    const key = `${sensor.id}/${signal}`;
    if (!limits[key]) {
      let low = Infinity, high = -Infinity;
      sensor[signal].forEach((row) => row.forEach((v) => { if (v < low) low = v; if (v > high) high = v; }));
      if (!isFinite(low)) { low = -1; high = 1; }
      const pad = (high - low) * 0.06 || 1;
      limits[key] = [low - pad, high + pad];
    }
    return limits[key];
  }

  function draw() {
    if (!data || !sensor) return;
    const scale = window.devicePixelRatio || 1, w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * scale) || canvas.height !== Math.round(h * scale)) {
      canvas.width = Math.round(w * scale);
      canvas.height = Math.round(h * scale);
    }
    const c = canvas.getContext("2d");
    c.setTransform(scale, 0, 0, scale, 0, 0);
    c.clearRect(0, 0, w, h);
    const L = 62, R = 14, T = 26, B = 30, centre = data.frames[frame];
    const x = (t) => L + (t - (centre - half)) / (2 * half) * (w - L - R);
    const [low, high] = limitsOf();
    const y = (v) => T + (high - v) / (high - low) * (h - T - B);
    c.font = "12px Roboto, 'Segoe UI', sans-serif";
    c.textBaseline = "middle";

    // level lines and their values
    const rough = (high - low) / 5, power = Math.pow(10, Math.floor(Math.log10(rough)));
    const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= rough);
    c.textAlign = "right";
    for (let v = Math.ceil(low / step) * step; v <= high; v += step) {
      const zero = Math.abs(v) < step / 1e6;
      c.strokeStyle = zero ? "#999490" : "#e6e1dd";
      c.lineWidth = 1;
      c.beginPath(); c.moveTo(L, y(v)); c.lineTo(w - R, y(v)); c.stroke();
      c.fillStyle = "#6a6561";
      c.fillText(String(Math.round(v / step) * step).slice(0, 8), L - 8, y(v));
    }
    // time along the bottom, counted from the frame on screen
    c.textAlign = "center";
    const every = plotSeconds > 4 ? 1 : 0.5;                    // seconds from one label to the next
    for (let n = -Math.floor(plotSeconds / 2 / every); n <= Math.floor(plotSeconds / 2 / every); n += 1) {
      const s = n * every, t = centre + s * 1e6;
      c.fillStyle = "#6a6561";
      c.textAlign = x(t) > w - R - 20 ? "right" : x(t) < L + 20 ? "left" : "center";     // keep the end labels inside
      c.fillText(s === 0 ? "frame on screen" : `${s > 0 ? "+" : "−"}${Math.abs(s)} s`, x(t), h - B + 16);
      c.strokeStyle = "#e6e1dd";
      c.beginPath(); c.moveTo(x(t), h - B); c.lineTo(x(t), h - B + 5); c.stroke();
    }
    c.textAlign = "left";
    c.fillStyle = "#19151c";
    c.fillText(`${NAMES[signal]} (${sensor[signal + "_unit"] || ""})`, L, 12);

    // a small mark for each video frame's timestamp; repeats fall on one another
    c.strokeStyle = "#999490";
    for (let k = firstAtOrAfter(data.frames, centre - half); k < count && data.frames[k] <= centre + half; k += 1) {
      c.beginPath(); c.moveTo(x(data.frames[k]), T); c.lineTo(x(data.frames[k]), T + 7); c.stroke();
    }
    // the three axes
    const from = Math.max(0, firstAtOrAfter(sensor.t, centre - half) - 1);
    const to = Math.min(sensor.t.length, firstAtOrAfter(sensor.t, centre + half) + 1);
    c.save();
    c.beginPath(); c.rect(L, T, w - L - R, h - T - B); c.clip();
    for (let axis = 0; axis < 3; axis += 1) {
      c.strokeStyle = COLOURS[axis];
      c.lineWidth = 1.6;
      c.beginPath();
      for (let k = from; k < to; k += 1) {
        const px = x(sensor.t[k]), py = y(sensor[signal][k][axis]);
        if (k === from) c.moveTo(px, py); else c.lineTo(px, py);
      }
      c.stroke();
    }
    c.restore();
    // the frame on screen
    c.strokeStyle = "#19151c";
    c.lineWidth = 1.5;
    c.beginPath(); c.moveTo(x(centre), T); c.lineTo(x(centre), h - B); c.stroke();
  }

  function note() {
    const words = [`Sensor file: ${data.sensor_file}. ${sensor.rate} samples a second.`,
      `The plot shows ${plotSeconds} s. Its upright scale covers this sensor's whole recording of the jump, so it stays still while the video plays.`];
    if (data.frames_in_mp4 !== null && data.frames_in_mp4 !== count) {
      words.push(`Warning: the copy of the video has ${data.frames_in_mp4} frames but there are ${count} timestamps, so frames and timestamps may not match.`);
    }
    $("jump-note").textContent = words.join(" ");
  }

  // ---- the controls ----

  const play = $("jump-play");
  const toggle = () => { if (video.paused) { if (frame >= count - 1) go(0); video.play(); } else video.pause(); };
  play.addEventListener("click", toggle);
  video.addEventListener("play", () => { play.textContent = "Pause"; });
  video.addEventListener("pause", () => { play.textContent = "Play"; });
  $("jump-back").addEventListener("click", () => go(frame - 1));
  $("jump-forward").addEventListener("click", () => go(frame + 1));
  seek.addEventListener("input", () => go(parseInt(seek.value, 10)));
  $("jump-speed").addEventListener("change", (e) => { video.playbackRate = parseFloat(e.target.value); keep("jump-speed", e.target.value); });
  $("jump-sensor").addEventListener("change", (e) => { sensor = data.sensors[e.target.value]; keep("jump-sensor", sensor.label); note(); draw(); });
  $("jump-signal").addEventListener("change", (e) => { signal = e.target.value; keep("jump-signal", signal); draw(); });
  window.addEventListener("resize", draw);
  document.addEventListener("keydown", (e) => {
    if (!data || e.target.closest("select, input, textarea")) return;
    if (e.key === "ArrowLeft") { go(frame - 1); e.preventDefault(); }
    if (e.key === "ArrowRight") { go(frame + 1); e.preventDefault(); }
    if (e.key === " ") { toggle(); e.preventDefault(); }
  });

  begin();
})();
