import { api, esc, icons, icon, stamp, waveform } from "./design.js";
import { capture } from "./capture.js";
const main = document.querySelector("main"),
  $ = (s) => document.querySelector(s);
let lectures = [],
  stats = {},
  health = {},
  job = null,
  serial = 0,
  focusSearch = false,
  tab = "Overview",
  observer,
  model = localStorage.getItem("folio.model") || "";
const selected = () => model || health.default || "";
const fmt = (n) => Number(n || 0).toLocaleString(),
  name = (l) => l.subject?.trim() || "Lecture " + String(l.id).padStart(3, "0");
function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.hidden = false;
  clearTimeout(t.timeout);
  t.timeout = setTimeout(() => (t.hidden = true), 5000);
}
function cards(items) {
  return items.length
    ? '<div class="cards">' +
        items
          .map(
            (l) =>
              '<a class="card" href="#lecture/' +
              l.id +
              '"><div class="cover c' +
              ((l.id + 2) % 3) +
              '"><span class="badgeicon">' +
              icon("headphones") +
              '</span></div><div class="cardbody"><div class="tag">' +
              esc(l.created_at?.slice(0, 10)) +
              "</div><h3>" +
              esc(name(l)) +
              '</h3><div class="meta">' +
              icon("clock") +
              stamp(l.duration_seconds) +
              " <span>·</span> " +
              fmt(l.word_count) +
              " words</div></div></a>",
          )
          .join("") +
        "</div>"
    : '<div class="empty">No lectures here yet. Record a lecture or import an audio file to get started.</div>';
}
function home() {
  main.innerHTML =
    '<div class="titlebar"><h1>Studio overview</h1><span class="date">' +
    esc(
      new Date()
        .toLocaleDateString(undefined, {
          weekday: "short",
          day: "numeric",
          month: "long",
        })
        .toUpperCase(),
    ) +
    '</span></div><section class="hero"><canvas aria-hidden="true"></canvas><div><div class="eyebrow">' +
    icon("wave") +
    ' CAPTURE STUDIO</div><h2>Your next lecture<br>starts here.</h2><p>Record a session or turn saved audio into study notes.</p><div class="actions"><button class="btn primary" id="record">' +
    icon("mic") +
    ' New recording</button><button class="btn secondary" id="upload">' +
    icon("upload") +
    ' Import audio</button></div></div></section><div id="job"></div><div class="stats">' +
    [
      ["books", "Saved lectures", fmt(stats.total_lectures)],
      [
        "clock",
        "Lecture time",
        Math.round((stats.total_seconds || 0) / 60) + " min",
      ],
      ["lines", "Transcript words", fmt(stats.total_words)],
    ]
      .map(
        ([i, label, value]) =>
          '<div class="stat"><i class="badgeicon">' +
          icon(i) +
          '</i><div><span class="statlabel">' +
          label.toUpperCase() +
          '</span><span class="statvalue">' +
          value +
          "</span></div></div>",
      )
      .join("") +
    '</div><div class="sectionhead"><h2>Recent lectures</h2><a class="textlink" href="#library">View library →</a></div>' +
    cards(lectures.slice(0, 3));
  observer = new ResizeObserver(() => {
    const c = $(".hero canvas");
    if (c) waveform(c);
  });
  observer.observe($(".hero"));
  $("#record").onclick = () => openCapture("record");
  $("#upload").onclick = () => openCapture("upload");
  renderJob();
}
function library() {
  main.innerHTML =
    '<div class="titlebar"><h1>Lecture library</h1><button id="upload" class="btn primary">' +
    icon("upload") +
    ' Import audio</button></div><input class="search" id="query" aria-label="Search lectures" placeholder="Search by title or date"><div id="list"></div>';
  $("#upload").onclick = () => openCapture("upload");
  const search = () => {
    const q = $("#query").value.toLowerCase();
    const found = lectures.filter((l) =>
      (name(l) + " " + l.created_at).toLowerCase().includes(q),
    );
    $("#list").innerHTML =
      found.length || !q
        ? cards(found)
        : '<div class="empty">No lectures match this search.</div>';
  };
  $("#query").oninput = search;
  search();
}
function settings() {
  const models = [
    ...new Set(
      [health.default, selected(), ...(health.models || [])].filter(Boolean),
    ),
  ];
  main.innerHTML =
    '<h1>Studio settings</h1><section class="panel"><h2>Local models</h2><label>Summarization model<select id="model">' +
    models
      .map(
        (m) =>
          "<option " +
          (m === selected() ? "selected" : "") +
          ">" +
          esc(m) +
          "</option>",
      )
      .join("") +
    '</select></label><p>Choose the lecture-gemma2-qlora model to use the trained adapter.</p><div class="row">Ollama · ' +
    (health.online
      ? "Connected"
      : "Unavailable — start Ollama to generate notes") +
    '</div><div class="row">Speech recognition · Whisper ' +
    esc(health.speech_model) +
    ' · English</div><div class="row">Lecture storage · MySQL · ' +
    (health.database?.online ? 'Connected' : 'Unavailable') + '</div></section>';
  $("#model").onchange = (e) => {
    model = e.target.value;
    localStorage.setItem("folio.model", model);
    toast("Model preference saved");
  };
}
function openCapture(mode) {
  capture(mode, selected, (accepted) => {
    job = accepted;
    if (location.hash === "#home") route();
    else location.hash = "home";
  });
}
function renderJob() {
  const node = $("#job");
  if (!node) return;
  if (!job) {
    node.innerHTML = "";
    return;
  }
  node.innerHTML =
    '<div class="panel job"><div class="jobline"><strong>' +
    esc(
      job.stage === "failed"
        ? "Processing needs attention"
        : job.stage === "complete"
          ? "Lecture ready"
          : "Processing lecture",
    ) +
    "</strong><span>" +
    job.progress +
    "%</span></div><p>" +
    esc(job.message) +
    '</p><progress value="' +
    job.progress +
    '" max="100"></progress>' +
    (job.lecture_id
      ? '<a class="btn" href="#lecture/' +
        job.lecture_id +
        '">Open lecture →</a>'
      : "") +
    (job.stage === "failed" && job.audio_file
      ? '<a class="btn" href="/api/v1/jobs/' +
        esc(job.id) +
        '/audio">Download original audio</a>'
      : "") +
    "</div>";
}
function detail(l) {
  const m = l.metadata || {},
    d = m.source_notes || {},
    sections = d.sections || [],
    tabs = ["Overview", "Topic notes", "Assignments", "Transcript"];
  main.innerHTML =
    '<a class="textlink" href="#library">← Lecture library</a><div class="titlebar"><h1>' +
    esc(name(l)) +
    "</h1>" +
    (l.summary
      ? '<a class="btn" href="/api/v1/lectures/' +
        l.id +
        '/pdf">Download PDF</a>'
      : "") +
    '</div><div class="meta">' +
    esc(l.created_at) +
    " · " +
    stamp(l.duration_seconds) +
    " · " +
    fmt(l.word_count) +
    " words</div>" +
    (l.audio_parts
      ? '<div class="panel">' +
        (l.audio_parts > 1
          ? '<label>Audio part<select id="audioPart">' +
            Array.from(
              { length: l.audio_parts },
              (_, i) =>
                '<option value="' + i + '">Part ' + (i + 1) + "</option>",
            ).join("") +
            "</select></label>"
          : "") +
        '<audio controls preload="none" src="/api/v1/lectures/' +
        l.id +
        '/audio"></audio></div>'
      : "") +
    '<div class="tabs">' +
    tabs
      .map(
        (t) =>
          '<button class="btn" aria-pressed="' +
          (t === tab) +
          '">' +
          t +
          "</button>",
      )
      .join("") +
    '</div><section class="panel" id="content"></section><div class="actions"><button id="regen" class="btn">Regenerate notes</button></div>';
  if ($("#audioPart"))
    $("#audioPart").onchange = (e) =>
      (document.querySelector("audio").src =
        "/api/v1/lectures/" + l.id + "/audio?part=" + e.target.value);
  document.querySelectorAll(".tabs button").forEach(
    (b) =>
      (b.onclick = () => {
        tab = b.textContent;
        detail(l);
      }),
  );
  $("#regen").onclick = () => generate(l);
  const actions = $("#regen").parentElement;
  const download = document.createElement("button");
  download.className = "btn";
  download.textContent = "Download transcript";
  download.onclick = () => {
    const link = document.createElement("a");
    const text = l.segments.length ? l.segments.map(p => stamp(p.start) + " – " + stamp(p.end) + "  " + p.text).join("\n") : l.transcript;
    link.href = URL.createObjectURL(new Blob([text], {type: "text/plain;charset=utf-8"}));
    link.download = "lecture-" + l.id + "-transcript.txt";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  actions.append(download);
  if (l.sharing_enabled && l.summary) {
    const share = document.createElement("button");
    share.className = "btn";
    share.textContent = "Share to Telegram";
    share.onclick = async () => {
      if (!confirm("Send these notes and their source excerpts to the configured Telegram chat?")) return;
      share.disabled = true;
      try {
        await api("/lectures/" + l.id + "/share", {method: "POST", body: JSON.stringify({confirmed: true})});
        toast("Notes sent to Telegram.");
      } catch (err) {toast(err.message)} finally {share.disabled = false}
    };
    actions.append(share);
  }
  const content = $("#content");
  const point = (p) =>
    '<details class="point"><summary>' +
    esc(p.text) +
    (p.status === "needs_review" ? " · Needs review" : "") +
    "</summary>" +
    (p.evidence || [])
      .map(
        (e) =>
          '<div class="quote"><span class="timecode">' +
          stamp(e.start) +
          "–" +
          stamp(e.end) +
          "</span> " +
          esc(e.quote) +
          "</div>",
      )
      .join("") +
    "</details>";
  const all = sections.flatMap((s) => s.points || []);
  if (tab === "Transcript") {
    content.innerHTML =
      "<h2>Transcript</h2><p>Correct the text and save a new revision to regenerate its notes.</p>" +
      (l.segments.length
        ? l.segments
            .map(
              (p, i) =>
                '<label><span class="timecode">' +
                stamp(p.start) +
                " – " +
                stamp(p.end) +
                '</span><textarea data-n="' +
                i +
                '">' +
                esc(p.text) +
                "</textarea></label>",
            )
            .join("")
        : '<label>Lecture text<textarea id="legacy">' +
          esc(l.transcript) +
          "</textarea></label>") +
      '<button class="btn" id="correct">Save corrected revision</button>';
    $("#correct").onclick = () =>
      generate(
        l,
        l.segments.length
          ? {
              segments: l.segments.map((p, i) => ({
                ...p,
                text: document.querySelector('[data-n="' + i + '"]').value,
              })),
            }
          : { transcript: $("#legacy").value },
      );
  } else if (tab === "Assignments") {
    content.innerHTML =
      "<h2>Assignments</h2>" +
      (d.assignments?.length
        ? d.assignments
            .map(
              (a) =>
                '<div class="row"><strong>' +
                esc(a.task) +
                "</strong><p>" +
                esc(a.owner || "Owner unstated") +
                " · " +
                esc(a.deadline || "Deadline unstated") +
                " · " +
                esc(a.state) +
                (a.needs_review ? " · Needs review" : "") +
                "</p></div>",
            )
            .join("")
        : "<p>No structured assignments are available for this lecture.</p>");
  } else if (tab === "Topic notes") {
    content.innerHTML = sections.length
      ? sections
          .map(
            (s) =>
              "<h3>" + esc(s.topic) + "</h3>" + s.points.map(point).join(""),
          )
          .join("")
      : "<p>This lecture has no section breakdown.</p>";
  } else {
    const overview = d.overview_ids
      ?.map((id) => all.find((p) => p.claim_id === id))
      .filter(Boolean);
    content.innerHTML =
      "<h2>Study notes</h2>" +
      (overview?.length
        ? overview.map(point).join("")
        : '<div class="notes">' +
          esc(
            l.summary ||
              "Transcript saved. Generate notes when the model is ready.",
          ) +
          "</div>");
  }
  if (tab === "Overview") {
    const t = m.processing_timings || {};
    const info = [
      m.model,
      m.audio_quality?.grade ? "Audio quality · " + m.audio_quality.grade : "",
      Number.isFinite(t.asr_seconds)
        ? "Transcription · " + t.asr_seconds + "s"
        : "",
      Number.isFinite(t.summary_seconds)
        ? "Notes · " + t.summary_seconds + "s"
        : "",
    ].filter(Boolean);
    if (info.length) {
      const p = document.createElement("p");
      p.className = "runinfo";
      p.textContent = info.join("   /   ");
      content.append(p);
    }
  }
  const issues = [
    ...(m.capture_warnings || []),
    ...(m.processing_errors || []),
    ...(d.uncertainties || []),
  ];
  issues.forEach((x) => {
    let p = document.createElement("p");
    p.className = "warning";
    p.textContent = x;
    content.append(p);
  });
}
async function generate(l, edits = {}) {
  try {
    const m = l.metadata || {};
    const warnings = [
      ...(m.capture_warnings || []),
      ...(m.processing_errors || []),
    ];
    if (
      warnings.length &&
      !confirm(warnings.join("\n") + "\nGenerate from these passages?")
    )
      return;
    job = await api("/lectures/" + l.id + "/notes", {
      method: "POST",
      body: JSON.stringify({
        model: selected(),
        acknowledge_gaps: true,
        ...edits,
      }),
    });
    location.hash = "home";
  } catch (e) {
    toast(e.message);
  }
}
async function route() {
  const id = ++serial;
  observer?.disconnect();
  const hash = location.hash.slice(1) || "home";
  const [page, key] = hash.split("/");
  const labels = {
    home: "Overview",
    library: "Lecture library",
    lecture: "Lecture notes",
    settings: "Studio settings",
  };
  $("#crumb").textContent = labels[page] || "Overview";
  document
    .querySelectorAll("[data-nav]")
    .forEach((e) =>
      e.classList.toggle(
        "active",
        e.dataset.nav === (page === "lecture" ? "library" : page),
      ),
    );
  try {
    if (page === "settings") {
      health = await api("/health");
      if (id === serial) settings();
      return;
    }
    const data = await api("/lectures");
    if (id !== serial) return;
    lectures = data.lectures;
    stats = data.stats;
    if (page === "library") {
      library();
      if (focusSearch) $("#query").focus();
      focusSearch = false;
    }
    else if (page === "lecture" && /^\d+$/.test(key)) {
      const l = await api("/lectures/" + key);
      if (id === serial) {
        tab = "Overview";
        detail(l);
      }
    } else home();
  } catch (e) {
    if (id === serial)
      main.innerHTML =
        '<div class="panel warning">' +
        esc(e.message) +
        ' <a href="#home">Back to overview</a></div>';
  }
}
async function poll() {
  try {
    let prev = job;
    job = (await api("/jobs")).job;
    if (
      ["complete", "failed"].includes(job?.stage) &&
      prev?.stage !== job.stage &&
      (!location.hash || location.hash === "#home")
    )
      await route();
    renderJob();
  } catch {
    const node = $("#job");
    if (node)
      node.textContent = "Connection interrupted. Reconnecting to the studio…";
  } finally {
    setTimeout(
      poll,
      job && !["failed", "complete"].includes(job.stage) ? 1200 : 6000,
    );
  }
}
icons();
$(".skip").onclick = (event) => {event.preventDefault(); main.focus()};
$("#find").onclick = () => {
  if ($("#query")) $("#query").focus();
  else {focusSearch = true; location.hash = "library"}
};
window.addEventListener("hashchange", route);
route();
api("/health")
  .then((h) => (health = h))
  .catch(() => {});
poll();
