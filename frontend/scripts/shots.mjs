import puppeteer from "puppeteer-core";

const API = "http://127.0.0.1:8000";
const WEB = "http://127.0.0.1:3000";
const SESSION = process.env.SHOT_SESSION || "shotsession0001";
const OUT = "/workspace/datamind-ai/docs/screenshots";
const H = { "X-Session-Id": SESSION, "Content-Type": "application/json" };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function api(path, init = {}) {
  const res = await fetch(API + path, { ...init, headers: { ...H, ...(init.headers || {}) } });
  if (!res.ok) throw new Error(`${path} -> ${res.status} ${await res.text()}`);
  return res.json();
}

async function seed() {
  const demo = await api("/api/datasets/demo", { method: "POST" });
  const dataset = demo.dataset;
  const run1 = await api("/api/agent/run", { method: "POST", body: JSON.stringify({ request: "Analyze business performance: best products, revenue trend and unusual orders", dataset_id: dataset.id }) });
  const run2 = await api("/api/agent/run", { method: "POST", body: JSON.stringify({ request: "Which region leads revenue and generate a report", dataset_id: dataset.id }) });
  console.log(JSON.stringify({ dataset, conversation_id: run1.conversation_id, report_run: run2.conversation_id }));
}

async function shoot(url, file, { fullPage = false, waitFor = null, settle = 1600, width = 1440, height = 960 } = {}) {
  const browser = await puppeteer.launch({
    executablePath: "/usr/bin/google-chrome",
    headless: "new",
    args: ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--disable-software-rasterizer", "--js-flags=--max-old-space-size=512", "--window-size=1440,960"],
  });
  try {
    const page = await browser.newPage();
    await page.setViewport({ width, height, deviceScaleFactor: 1 });
    await page.evaluateOnNewDocument((session, ds) => {
      window.localStorage.setItem("datamind.session", session);
      if (ds) window.localStorage.setItem("datamind.activeDataset", JSON.stringify(ds));
    }, SESSION, globalThis.__ds || null);
    await page.goto(WEB + url, { waitUntil: "networkidle2", timeout: 45000 });
    if (waitFor) await page.waitForFunction(waitFor, { timeout: 45000 });
    await sleep(settle);
    await page.screenshot({ path: `${OUT}/${file}`, fullPage });
    console.log("shot", file);
  } finally {
    await browser.close().catch(() => undefined);
  }
}

const cmd = process.argv[2];
if (cmd === "seed") {
  await seed();
} else {
  globalThis.__ds = JSON.parse(process.env.SHOT_DATASET || "null");
  const conv = process.env.SHOT_CONV || "";
  const ds = globalThis.__ds?.id || "";
  await shoot("/", "01-landing.png", { fullPage: true, settle: 1800 });
  await shoot("/app", "02-overview.png", { waitFor: () => document.body.innerText.toLowerCase().includes("data quality") });
  await shoot(`/app/datasets/${ds}`, "03-dataset.png", { waitFor: () => document.body.innerText.toLowerCase().includes("preview") });
  await shoot("/app/settings", "04-settings.png", { waitFor: () => document.body.innerText.toLowerCase().includes("registered tools") });
  await shoot(`/app/analyst?conversation=${conv}`, "05-analyst.png", { waitFor: () => document.body.innerText.toLowerCase().includes("all findings verified"), settle: 2600, height: 1200 });
  await shoot("/app/reports", "06-reports.png", { waitFor: () => document.body.innerText.toLowerCase().includes("executive summary") || document.body.innerText.includes("HTML") });
  await shoot("/app/history", "07-history.png", { waitFor: () => document.body.innerText.toLowerCase().includes("every run") });
  await shoot("/app/analyst", "08-mobile-analyst.png", { width: 414, height: 900, waitFor: () => document.body.innerText.toLowerCase().includes("ask your data anything") });
  await shoot("/", "09-mobile-landing.png", { width: 414, height: 900, fullPage: true });
}
