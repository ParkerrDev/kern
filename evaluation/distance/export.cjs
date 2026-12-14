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
const data = study === "original" ? archive : archive[study];
const output = "docs/" + race.files[study] + ".mp4";

async function exportMovie() {
  const surface = createCanvas(1080, 1350);
  const context = surface.getContext("2d");
  const icons = await loadImage("docs/race-icons.png");
  const mark = await loadImage(fs.readFileSync("docs/mark.svg"));
  const entries = race.rows(data, "large", "ms");
  const draw = race.scene(context, createCanvas, icons, mark, entries, "ms", data.large.note);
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
