import { mkdirSync, existsSync, copyFileSync, rmSync } from "node:fs";
import { join, resolve } from "node:path";
import { spawn } from "node:child_process";
import { setTimeout as delay } from "node:timers/promises";
import { chromium } from "playwright";

const ROOT = process.cwd();
const HOST = "127.0.0.1";
const PORT = Number(process.env.GONGZHI_VIDEO_PORT ?? "8010");
const APP_URL = `http://${HOST}:${PORT}/`;
const OUT_DIR = join(ROOT, "artifacts", "demo_video");
const RAW_DIR = join(OUT_DIR, "raw");
const MP4 = join(OUT_DIR, "gongzhi-competition-demo.mp4");
const WEBM = join(OUT_DIR, "gongzhi-competition-demo.webm");

const chromeCandidates = [
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
  "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  join(process.env.LOCALAPPDATA ?? "", "Google/Chrome/Application/chrome.exe"),
  join(process.env.LOCALAPPDATA ?? "", "Microsoft/Edge/Application/msedge.exe")
];

function findBrowser() {
  return chromeCandidates.find((path) => path && existsSync(path));
}

async function requestJson(path, timeoutMs = 5000, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(new URL(path, APP_URL), { ...options, signal: controller.signal });
    if (!response.ok) throw new Error(`${response.status} ${response.statusText}`);
    return await response.json();
  } finally {
    clearTimeout(timer);
  }
}

async function waitForServer() {
  for (let i = 0; i < 90; i += 1) {
    try {
      await requestJson("/api/system/self-check", 20000);
      return true;
    } catch {
      await delay(1000);
    }
  }
  throw new Error(`Server did not become healthy at ${APP_URL}`);
}

function startServer() {
  const env = {
    ...process.env,
    GONGZHI_MODE: "competition-demo",
    TEXT_PROVIDER: "ollama",
    VISION_PROVIDER: "ollama",
    TEXT_MODEL: "qwen3.6-35b-ts:latest",
    VISION_MODEL: "moondream",
    UNLIMITED_OCR_OLLAMA_MODEL: "unlimitedocrlocal:latest",
    COMPETITION_DEMO_MAX_ISSUES: "12",
    GONGZHI_PORT: String(PORT),
    PYTHONPATH: join(ROOT, "src")
  };
  return spawn("python", [join(ROOT, "scripts", "start_web.py")], { cwd: ROOT, env, windowsHide: true, stdio: ["ignore", "pipe", "pipe"] });
}

function run(command, args) {
  return new Promise((resolvePromise, reject) => {
    const child = spawn(command, args, { cwd: ROOT, windowsHide: true, stdio: "inherit" });
    child.on("exit", (code) => (code === 0 ? resolvePromise() : reject(new Error(`${command} exited ${code}`))));
  });
}

async function ensureServer() {
  try {
    await requestJson("/api/system/self-check", 20000);
    return null;
  } catch {
    const server = startServer();
    server.stdout.on("data", (data) => process.stdout.write(`[server] ${data}`));
    server.stderr.on("data", (data) => process.stderr.write(`[server] ${data}`));
    server.on("exit", (code) => process.stdout.write(`[server exited] ${code}\n`));
    await waitForServer();
    return server;
  }
}

async function record() {
  mkdirSync(RAW_DIR, { recursive: true });
  rmSync(RAW_DIR, { recursive: true, force: true });
  mkdirSync(RAW_DIR, { recursive: true });
  const executablePath = findBrowser();
  if (!executablePath) throw new Error("No local Chrome or Edge executable found.");

  const browser = await chromium.launch({ executablePath, headless: true });
  const context = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    recordVideo: { dir: RAW_DIR, size: { width: 1280, height: 720 } }
  });
  const page = await context.newPage();
  try {
    await page.goto(APP_URL, { waitUntil: "networkidle" });
    await page.getByRole("button", { name: /系统自检/ }).click();
    await page.locator(".selfCheckPanel").waitFor({ state: "visible", timeout: 30000 });
    await delay(3500);

    await page.getByRole("button", { name: /进入比赛演示/ }).first().focus();
    await delay(1800);

    await page.goto(new URL("/artifacts/competition_demo/comparison.html", APP_URL).toString(), { waitUntil: "networkidle" });
    await delay(4500);
    await page.mouse.wheel(0, 520);
    await delay(3000);

    await page.goto(new URL("/artifacts/competition_demo/final_report.html", APP_URL).toString(), { waitUntil: "networkidle" });
    await delay(5000);
    await page.mouse.wheel(0, 620);
    await delay(3000);

    await page.goto(APP_URL, { waitUntil: "networkidle" });
    await page.locator(".issue").first().click();
    await page.locator(".issueDetail").waitFor({ state: "visible", timeout: 30000 });
    await delay(5000);
  } finally {
    const video = page.video();
    await context.close();
    await browser.close();
    if (!video) throw new Error("Playwright did not produce a video.");
    copyFileSync(await video.path(), WEBM);
  }
}

async function convertToMp4() {
  await run("ffmpeg", ["-y", "-i", WEBM, "-vf", "scale=1280:720:flags=lanczos", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", MP4]);
  rmSync(WEBM, { force: true });
  rmSync(RAW_DIR, { recursive: true, force: true });
}

const server = await ensureServer();
try {
  console.log("Preparing competition demo artifacts...");
  await requestJson("/api/competition/demo/run", 300000, { method: "POST" });
  await record();
  await convertToMp4();
  console.log(`MP4 written: ${MP4}`);
} finally {
  if (server) {
    server.kill();
    await delay(1000);
  }
}
