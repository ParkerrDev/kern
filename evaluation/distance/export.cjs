// Run from the repository root after refreshing docs/race-data.js.
const fs = require("node:fs");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const { createCanvas, loadImage } = require("@napi-rs/canvas");
const race = require("../../docs/race.js");
const archive = require("../../docs/race-data.js");
const studies = process.argv.slice(2).map(arg => arg.slice(2));
if (studies.length > 1 || (studies.length && !Object.hasOwn(race.files, studies[0]))) {
  throw new Error("Choose one race from " + Object.keys(race.files).join(", "));
}
const study = studies[0] || "original";
fs.mkdirSync("build/race", { recursive: true });
const data = study === "original" ? archive : archive[study];
const output = "build/race/" + race.files[study] + ".mp4";

function scene(ctx, makeCanvas, icons, mark, logos, entries, metric, note, compact = false) {
  const width = compact ? 660 : 1080;
  const start = compact ? 294 : 434;
  const bg = makeCanvas(width, 1350);
  const base = bg.getContext("2d");
  const mono = '"Nimbus Mono PS", "Courier New", "Liberation Mono", monospace';
  base.fillStyle = "#fafafa";
  base.fillRect(0, 0, width, 1350);
  base.textAlign = "center";
  base.fillStyle = "#1b1b1c";
  base.font = (compact ? "bold 42px " : "bold 51px ") + mono;
  base.fillText("Levenshtein Distance", width / 2, 99);
  base.fillStyle = "#ececec";
  base.fillRect(compact ? 10 : 34, 156, width - (compact ? 20 : 68), 1105);
  base.fillStyle = "#545458";
  base.font = "24px " + mono;
  base.fillText(note, width / 2, 1314, width - 50);
  base.textAlign = "left";
  const offset = compact ? -24 : 0;
  const step = 1083 / entries.length;
  const radius = Math.min(40, step * 0.65);
  const dots = entries.map((row, index) => {
    const y = Math.round(167 + (index + 0.5) * step);
    const kern = row.key === "kern";
    const accent = kern;
    if (row.icon === null) base.drawImage(mark, 45 + offset, y - 24, 48, 48);
    else if (logos.has(row.icon)) base.drawImage(logos.get(row.icon), 47 + offset, y - 25, 44, 50);
    else base.drawImage(icons, 0, row.icon * 57, 60, 57, 39 + offset, y - 28, 60, 57);
    base.fillStyle = kern ? "#1b321c" : "#404042";
    base.fillRect(106 + offset, y - 24, start - 106 - offset, 48);
    if (accent) {
      base.fillStyle = row.color;
      base.fillRect(106 + offset, y - 24, 6, 48);
    }
    base.fillStyle = "#fff";
    base.font = (accent ? "bold " : "") + "24px " + mono;
    if (compact) {
      base.font = "bold 23px " + mono;
      base.fillText(row.name, 95, y - 3, 190);
      base.font = "22px " + mono;
      base.fillText(row.label, 95, y + 19, 190);
    } else {
      base.fillText(row.name + " (" + row.label + ")", 119, y + 8, 303);
    }
    const dot = makeCanvas(112, 112);
    const c = dot.getContext("2d");
    c.shadowColor = "#0003";
    c.shadowOffsetX = 3;
    c.shadowOffsetY = 6;
    c.shadowBlur = 10;
    c.fillStyle = row.color;
    c.beginPath();
    c.arc(56, 56, radius, 0, 2 * Math.PI);
    c.fill();
    if (kern) {
      c.shadowColor = "transparent";
      c.strokeStyle = "#355615";
      c.lineWidth = 2;
      c.stroke();
    }
    return { dot, y, value: row.value };
  });
  // Only measured time has a natural playback rate. Normalize other units
  // to the median lane so very different scales remain readable.
  // Slow down the short output comparison so the fastest dot remains trackable at 60 fps.
  const multiplier = entries.some(row => row.key === "oldDirect") ? 8 : 1;
  const scale = ["ms", "cpu"].includes(metric) ? multiplier : 500 / entries[Math.floor(entries.length / 2)].value;
  return seconds => {
    ctx.drawImage(bg, 0, 0);
    for (const { dot, y, value } of dots) {
      const duration = value * scale;
      const at = time => start + radius + (width - start - (compact ? 16 : 68) - radius * 2) * race.position(time, duration);
      // Sample the preceding frame for lanes that travel over a diameter per frame.
      if (seconds > 0.5 && duration < 55) {
        for (let i = 10; i > 0; i--) {
          ctx.globalAlpha = (11 - i) / 120;
          ctx.drawImage(dot, at(seconds - i / 600) - 56, y - 56);
        }
        ctx.globalAlpha = 1;
      }
      ctx.drawImage(dot, at(seconds) - 56, y - 56);
    }
  };
}
async function exportMovie() {
  const surface = createCanvas(1080, 1350);
  const context = surface.getContext("2d");
  const icons = await loadImage("docs/race-icons.png");
  const mark = await loadImage(fs.readFileSync("docs/mark.svg"));
  const entries = race.rows(data, "large", "ms");
  const logos = new Map();
  for (const {icon} of entries) {
    if (typeof icon === "string" && !logos.has(icon))
      logos.set(icon, await loadImage(fs.readFileSync("docs/logos/" + icon)));
  }
  const draw = scene(context, createCanvas, icons, mark, logos, entries, "ms", data.large.note);
  const movie = spawn("ffmpeg", ["-loglevel", "error", "-y", "-f", "rawvideo",
    "-pixel_format", "rgba", "-video_size", "1080x1350", "-framerate", "60",
    "-i", "pipe:0", "-an", "-c:v", "libx264", "-threads", "4", "-crf", "16",
    "-pix_fmt", "yuv420p", "-movflags", "+faststart", output],
    { stdio: ["pipe", "ignore", "inherit"] });
  const exit = once(movie, "close");
  for (let frame = 0; frame < 960; frame++) {
    draw(frame / 60);
    if (!movie.stdin.write(surface.data())) await once(movie.stdin, "drain");
  }
  movie.stdin.end();
  const [status] = await exit;
  if (status !== 0) throw new Error("FFmpeg failed");
}
exportMovie().catch(err => { console.error(err); process.exitCode = 1; });
