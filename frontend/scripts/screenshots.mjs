import puppeteer from "puppeteer-core";

const API = "http://127.0.0.1:8000";
const WEB = "http://127.0.0.1:3000";
const SESSION = "shotsession0001";
const OUT = "/workspace/datamind-ai/docs/screenshots";
const headers = { "X-Session-Id": SESSION, "Content-Type": "application/json" };

async function api(path, init = {}) {
  const res = await fetch(API + path, { ...init, headers: { ...headers, ...(init.headers || {}) } });
  if (!res.ok) throw new Error(`${path} -> ${res.status} ${await res.text()}`);
  return res.json();
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const demo = await api("/api/datasets/demo", { method: "POST" });
const dataset = demo.dataset;
console.log("dataset", dataset.id, dataset.rows);

await api("/api/agent/run", { method: "POST", body: JSON.stringify({ request: "Analyze business performance: best products, revenue trend and unusual orders", dataset_id: dataset.id }) });
await api("/api/agent/run", { method: "POST", body: JSON.stringify({ request: "Which region leads revenue and generate a report", dataset_id: dataset.id }) });
console.log("seeded analyses + report");

const browser = await puppeteer.launch({
  executablePath: "/usr/bin/google-chrome",
  headless: "new",
  args: ["--no-sandbox", "--disable-dev-shm-usage", "--font-render-hinting=none"],
});

const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 960, deviceScaleFactor: 1 });
await page.evaluateOnNewDocument(
  (session, ds) => {
    window.localStorage.setItem("datamind.session", session);
    window.localStorage.setItem("datamind.activeDataset", JSON.stringify(ds));
  },
  SESSION,
  { id: dataset.id, name: dataset.name, rows: dataset.rows, is_demo: true },
);

async function shot(url, file, { fullPage = false, waitFor = null, settle = 1500 } = {}) {
  await page.goto(WEB + url, { waitUntil: "networkidle2", timeout: 60000 });
  if (waitFor) await page.waitForFunction(waitFor, { timeout: 90000 });
  await sleep(settle);
  await page.screenshot({ path: `${OUT}/${file}`, fullPage });
  console.log("shot", file);
}

await shot("/", "01-landing.png", { fullPage: true });
await shot("/app", "02-overview.png", { waitFor: () => document.body.innerText.includes("Data quality") });
await shot(`/app/datasets/${dataset.id}`, "03-dataset.png", { waitFor: () => document.body.innerText.includes("Preview") });
await shot("/app/settings", "04-settings.png", { waitFor: () => document.body.innerText.includes("Registered tools") });

await page.goto(`${WEB}/app/analyst?dataset=${dataset.id}`, { waitUntil: "networkidle2" });
await sleep(2000);
await page.waitForSelector("textarea");
await page.type("textarea", "Which products drive the most revenue, and how is revenue trending?");
await page.keyboard.press("Enter");
await page.waitForFunction(() => document.body.innerText.includes("All findings verified"), { timeout: 120000 });
await sleep(2500);
await page.screenshot({ path: `${OUT}/05-analyst.png` });
console.log("shot 05-analyst.png");

await page.evaluate(() => {
  const scroller = document.querySelector(".overflow-y-auto");
  if (scroller) scroller.scrollTop = scroller.scrollHeight;
});
await sleep(1500);
await page.screenshot({ path: `${OUT}/06-analyst-charts.png` });
console.log("shot 06-analyst-charts.png");

await shot("/app/reports", "07-reports.png", { waitFor: () => document.body.innerText.includes("HTML") });
await shot("/app/history", "08-history.png", { waitFor: () => document.body.innerText.includes("Every run") });

await page.setViewport({ width: 414, height: 900, deviceScaleFactor: 1 });
await shot("/app/analyst", "09-mobile-analyst.png", { waitFor: () => document.body.innerText.includes("Ask your data anything") });
await shot("/", "10-mobile-landing.png", { settle: 1000 });

await browser.close();
console.log("done");
