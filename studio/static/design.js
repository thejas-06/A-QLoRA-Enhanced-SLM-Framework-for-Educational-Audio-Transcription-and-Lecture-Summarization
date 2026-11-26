const paths = {
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  books: "M3 5h4v15H3z M10 4h4v16h-4z M16 6l3-1 3 14-3 1z",
  sliders: "M4 7h8m4 0h4M4 17h3m4 0h9 M12 4v6 M8 14v6",
  wave: "M2 10v4m4-8v12m4-16v20m4-17v14m4-11v8m4-6v4",
  shield: "M12 3l8 3v6c0 4-5 7-8 9-3-2-8-5-8-9V6z M8 12l3 3 5-6",
  mic: "M9 5a3 3 0 016 0v7a3 3 0 01-6 0z M5 11v1a7 7 0 0014 0v-1 M12 19v3m-4 0h8",
  upload: "M12 16V3m-5 5 5-5 5 5 M4 15v5h16v-5",
  search: "M17 17l5 5 M19 10a8 8 0 11-16 0 8 8 0 0116 0",
  clock: "M21 12a9 9 0 11-18 0 9 9 0 0118 0 M12 6v6l4 2",
  file: "M5 3h9l5 5v13H5z M14 3v6h5 M8 14h8m-8 3h6",
  close: "M5 5l14 14 M19 5L5 19",
  arrow: "M4 12h15m-6-6 6 6-6 6",
  lines: "M3 5h18M3 10h12M3 15h16M3 20h9",
  headphones: "M3 14v-3a9 9 0 0118 0v3M3 13h4v7H3z M17 13h4v7h-4z",
};
export function icon(n) {
  return (
    '<svg aria-hidden="true" viewBox="0 0 24 24"><path d="' +
    paths[n] +
    '"/></svg>'
  );
}
export function icons() {
  document
    .querySelectorAll("[data-icon]")
    .forEach((e) => (e.innerHTML = icon(e.dataset.icon)));
}
export function waveform(canvas) {
  const w = canvas.clientWidth,
    h = canvas.clientHeight,
    d = Math.min(2, window.devicePixelRatio || 1);
  canvas.width = w * d;
  canvas.height = h * d;
  const g = canvas.getContext("2d");
  g.scale(d, d);
  g.fillStyle = "#203f33";
  g.fillRect(0, 0, w, h);
  g.strokeStyle = "#aec89018";
  g.lineWidth = 0.6;
  for (let x = w * 0.48; x < w; x += 23) {
    g.beginPath();
    g.moveTo(x, 0);
    g.lineTo(x, h);
    g.stroke();
  }
  for (let y = 12; y < h; y += 23) {
    g.beginPath();
    g.moveTo(w * 0.49, y);
    g.lineTo(w, y);
    g.stroke();
  }
  for (let line = 0; line < 60; line++) {
    let t = line / 59;
    g.beginPath();
    for (let i = 0; i <= 240; i++) {
      let x = i / 240;
      let envelope = Math.exp(-Math.pow((x - 0.55) / 0.31, 2));
      let y =
        h *
        (0.55 +
          (t - 0.5) * 0.43 +
          envelope *
            (0.24 * Math.sin(x * 10 + t * 4.6) +
              0.115 * Math.sin(x * 19 + t * 5.3)));
      let px = w * (0.4 + x * 0.67);
      if (!i) g.moveTo(px, y);
      else g.lineTo(px, y);
    }
    g.strokeStyle = "rgba(195,239,147," + (0.29 + 0.45 * t) + ")";
    g.lineWidth = 0.85;
    g.stroke();
  }
  let fade = g.createLinearGradient(w * 0.28, 0, w * 0.62, 0);
  fade.addColorStop(0, "#19362e");
  fade.addColorStop(1, "#19362e00");
  g.fillStyle = fade;
  g.fillRect(0, 0, w * 0.62, h);
}
export function esc(x) {
  const e = document.createElement("span");
  e.textContent = String(x ?? "");
  return e.innerHTML.replaceAll('"', "&quot;").replaceAll("'", "&#39;");
}
export const stamp = (n) =>
  [Math.floor((n || 0) / 60), Math.floor((n || 0) % 60)]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
export async function api(path, init = {}) {
  const r = await fetch("/api/v1" + path, {
    ...init,
    headers: { "X-Studio-Request": "1", ...init.headers },
  });
  if (!r.ok) {
    let msg = "Request failed (" + r.status + ")";
    try {
      msg = (await r.json()).error || msg;
    } catch {}
    throw Error(msg);
  }
  return r.json();
}
