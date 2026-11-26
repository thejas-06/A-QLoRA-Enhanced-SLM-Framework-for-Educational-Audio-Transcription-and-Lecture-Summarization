import { api, stamp } from "./design.js";
export function capture(mode, getModel, onSent) {
  const dialog = document.querySelector("#capture"),
    body = document.querySelector("#captureBody"),
    actions = document.querySelector("#captureActions"),
    err = document.querySelector("#captureError"),
    title = document.querySelector("#title");
  let recorder,
    stream,
    parts = [],
    blob,
    timer,
    elapsed = 0,
    started = 0,
    waiting = false;
  function end() {
    clearInterval(timer);
    stream?.getTracks().forEach((t) => t.stop());
  }
  function close() {
    if (waiting) return;
    if (
      recorder &&
      recorder.state !== "inactive" &&
      !confirm("Discard this recording?")
    )
      return;
    if (recorder && recorder.state !== "inactive") {
      recorder.onstop = null;
      recorder.stop();
    }
    end();
    dialog.close();
  }
  function buttons(items) {
    actions.replaceChildren();
    actions.className = "actions";
    for (const [label, fn] of items) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "btn " + (!actions.children.length ? "primary" : "");
      b.textContent = label;
      b.onclick = async () => {
        err.textContent = "";
        try {
          await fn();
        } catch (e) {
          err.textContent = e.message;
        }
      };
      actions.append(b);
    }
  }
  async function send(file, name) {
    if (!file) throw Error("Choose audio first.");
    if (file.size > 128 * 1024 * 1024)
      throw Error("Choose a file under 128 MiB.");
    waiting = true;
    actions.querySelectorAll("button").forEach((b) => (b.disabled = true));
    try {
      const params = new URLSearchParams({
        filename: name,
        title: title.value.trim() || name,
        ...(getModel() ? { model: getModel() } : {}),
        vocabulary: document.querySelector("#vocabulary").value,
        detailed: document.querySelector("#detailed").checked,
        retain: document.querySelector("#retain").checked,
      });
      const job = await api("/jobs?" + params, { method: "POST", body: file });
      end();
      dialog.close();
      onSent(job);
    } finally {
      waiting = false;
      actions.querySelectorAll("button").forEach((b) => (b.disabled = false));
    }
  }
  function recordingButtons() {
    buttons([
      [
        recorder.state === "paused" ? "Resume" : "Pause",
        () => {
          if (recorder.state === "paused") {
            recorder.resume();
            started = Date.now();
          } else {
            elapsed += Date.now() - started;
            recorder.pause();
          }
          recordingButtons();
        },
      ],
      ["Finish recording", () => recorder.stop()],
    ]);
  }
  async function record() {
    if (!navigator.mediaDevices || !window.MediaRecorder)
      throw Error(
        "Microphone recording is unavailable in this browser. Try an audio upload.",
      );
    waiting = true;
    actions.firstChild.disabled = true;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      recorder = new MediaRecorder(stream);
      recorder.ondataavailable = (e) => {
        if (e.data.size) parts.push(e.data);
      };
      recorder.onstop = () => {
        blob = new Blob(parts, { type: recorder.mimeType });
        end();
        const audio = document.createElement("audio");
        audio.controls = true;
        audio.src = URL.createObjectURL(blob);
        dialog.addEventListener("close", () => URL.revokeObjectURL(audio.src), {
          once: true,
        });
        const backup = document.createElement("a");
        backup.className = "textlink";
        backup.textContent = "Save a copy of the recording";
        backup.href = audio.src;
        backup.download =
          "lecture." +
          (blob.type.includes("mp4")
            ? "mp4"
            : blob.type.includes("ogg")
              ? "ogg"
              : "webm");
        body.replaceChildren(audio, backup);
        buttons([
          [
            "Generate notes",
            () =>
              send(
                blob,
                "Recording." +
                  (blob.type.includes("mp4")
                    ? "mp4"
                    : blob.type.includes("ogg")
                      ? "ogg"
                      : "webm"),
              ),
          ],
        ]);
      };
      recorder.start(1000);
      started = Date.now();
      body.innerHTML = '<div class="recordtime on">00:00</div>';
      timer = setInterval(
        () =>
          (body.firstChild.textContent = stamp(
            (elapsed +
              (recorder.state === "recording" ? Date.now() - started : 0)) /
              1000,
          )),
        250,
      );
      recordingButtons();
    } catch (e) {
      end();
      throw e;
    } finally {
      waiting = false;
      actions.firstChild.disabled = false;
    }
  }
  title.value = "";
  document.querySelector("#vocabulary").value = "";
  document.querySelector("#detailed").checked = false;
  document.querySelector("#retain").checked = true;
  document.querySelector(".capture-options").open = false;
  err.textContent = "";
  document.querySelector("#dialogTitle").textContent =
    mode === "record" ? "New recording" : "Import audio";
  if (mode === "record") {
    body.innerHTML =
      '<div class="recordtime">00:00</div><p class="help">Allow microphone access when you start recording.</p>';
    buttons([["Start microphone", record]]);
  } else {
    body.innerHTML =
      '<label>Audio file<input id="file" type="file" accept="audio/*,.webm,.mp4"></label><p class="help">WAV, MP3, M4A, AAC, OGG, FLAC or WebM · Up to 128 MiB</p>';
    buttons([
      [
        "Generate notes",
        () => {
          const f = document.querySelector("#file").files[0];
          return send(f, f?.name);
        },
      ],
    ]);
  }
  document.querySelector("#close").onclick = close;
  dialog.oncancel = (e) => {
    e.preventDefault();
    close();
  };
  document.querySelector("#captureForm").onsubmit = (e) => e.preventDefault();
  dialog.showModal();
  title.focus();
}
