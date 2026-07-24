import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { chromium } from "playwright";

const ROOT = process.cwd();
let appUrl = process.env.GONGZHI_VERIFY_URL ?? "";
const candidateUrls = appUrl ? [appUrl] : ["http://127.0.0.1:8010/", "http://127.0.0.1:8000/"];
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

async function waitForServer() {
  for (let i = 0; i < 30; i += 1) {
    for (const url of candidateUrls) {
      try {
        const acceptance = await fetch(new URL("/api/acceptance/status", url));
        if (acceptance.ok) {
          const payload = await acceptance.json();
          if (Array.isArray(payload.passed) && Array.isArray(payload.failed)) {
            appUrl = url;
            return;
          }
        }
      } catch {
        // Retry while the local server starts.
      }
    }
    await delay(500);
  }
  throw new Error(`Local web app did not respond with the current acceptance API at ${candidateUrls.join(", ")}`);
}

const executablePath = findBrowser();
if (!executablePath) {
  throw new Error("No local Chrome or Edge executable found for Playwright verification.");
}

await waitForServer();
mkdirSync(join(ROOT, "artifacts"), { recursive: true });

const browser = await chromium.launch({ executablePath, headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 920 } });
  await page.goto(appUrl, { waitUntil: "networkidle" });
  await page.getByRole("button", { name: /载入演示/ }).click();
  await page.waitForLoadState("networkidle");
  const opsRibbon = page.locator(".opsRibbon");
  await opsRibbon.waitFor({ state: "visible" });
  const opsLabels = ["定位 OCR", "文档理解", "视觉核验", "文本解释", "规则引擎", "数据位置"];
  for (const label of opsLabels) {
    await opsRibbon.getByText(label, { exact: true }).waitFor({ state: "visible" });
  }
  await page.getByText(/本地验收/).waitFor({ state: "visible" });

  const targetIssue = page.locator(".issue").filter({ hasText: "DEMO-QUALITY-SHEET-NUMBER-001" }).first();
  await targetIssue.waitFor({ state: "visible" });
  await targetIssue.click();
  for (const label of [/生成来源/, /规则置信度/, /OCR 来源/, /证据说明/, /模型参与边界/]) {
    await page.getByText(label).waitFor({ state: "visible" });
  }

  const overlay = page.locator(".issueOverlayBox");
  await overlay.waitFor({ state: "visible" });
  const evidencePreview = page.locator(".evidencePreview img");
  await evidencePreview.waitFor({ state: "visible" });

  const overlayInfo = await overlay.evaluate((node) => {
    const rect = node.getBoundingClientRect();
    const stage = node.closest(".drawingStage");
    return {
      width: rect.width,
      height: rect.height,
      stageHasOverlay: stage?.getAttribute("data-has-overlay") === "true"
    };
  });

  if (!overlayInfo.stageHasOverlay || overlayInfo.width < 10 || overlayInfo.height < 10) {
    throw new Error(`Issue overlay did not render with a useful bbox: ${JSON.stringify(overlayInfo)}`);
  }

  const evidenceInfo = await evidencePreview.evaluate((node) => {
    const rect = node.getBoundingClientRect();
    return { width: rect.width, height: rect.height, src: node.getAttribute("src") };
  });

  if (!evidenceInfo.src?.includes("/artifacts/evidence/") || evidenceInfo.width < 100 || evidenceInfo.height < 10) {
    throw new Error(`Evidence preview did not render from an evidence artifact: ${JSON.stringify(evidenceInfo)}`);
  }

  const opsInfo = await opsRibbon.evaluate((node) => {
    const rect = node.getBoundingClientRect();
    return { width: rect.width, height: rect.height, text: node.textContent ?? "" };
  });

  if (opsInfo.width < 600 || opsInfo.height < 40 || !opsInfo.text.includes("规则引擎") || !opsInfo.text.includes("数据位置")) {
    throw new Error(`Runtime evidence ribbon did not render correctly: ${JSON.stringify(opsInfo)}`);
  }

  const verification = {
    ok: true,
    url: appUrl,
    screenshot: "artifacts/browser-overlay.png",
    overlay: overlayInfo,
    evidence: evidenceInfo,
    ops: opsInfo,
    checks: {
      runtimeEvidenceRibbon: true,
      acceptanceStatusVisible: true,
      issueOverlayVisible: true,
      evidencePreviewVisible: true,
      ocrSourceVisible: true,
      modelBoundaryVisible: true
    }
  };
  await page.screenshot({ path: join(ROOT, "artifacts", "browser-overlay.png"), fullPage: true });
  writeFileSync(join(ROOT, "artifacts", "browser_verification.json"), JSON.stringify(verification, null, 2), "utf-8");
  console.log(JSON.stringify(verification, null, 2));
} finally {
  await browser.close();
}
