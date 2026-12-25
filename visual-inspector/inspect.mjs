#!/usr/bin/env node
/**
 * Compound Visual Inspector — Reusable 2-Layer Playwright UI & Interaction Gate.
 *
 * Layer 1: Multi-viewport (1440x900 + 1280x800) layout, horizontal overflow,
 *          button occlusion, overlapping buttons, and runtime console/page errors.
 * Layer 2: Autonomous exploratory state crawler exercising clickable controls,
 *          modal/dialog scopes, forms, Light/Dark themes, and detecting dead buttons.
 */
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import {
  launchBrowser,
  attachErrorCollectors,
  auditLayoutAndVisibility,
  runCheck,
  assert,
  waitSettled,
} from "./lib/auditor.mjs";
import { crawlInteractivePaths } from "./lib/crawler.mjs";
import { writeReports } from "./lib/report.mjs";

function parseArgs(argv) {
  const args = { target: "", out: "", crawl: true, maxClicks: 100, offline: false };
  for (let i = 2; i < argv.length; i++) {
    if (argv[i] === "--target" && argv[i + 1]) args.target = argv[++i];
    else if (argv[i] === "--out" && argv[i + 1]) args.out = argv[++i];
    else if (argv[i] === "--no-crawl") args.crawl = false;
    else if (argv[i] === "--offline") args.offline = true;
    else if (argv[i] === "--max-clicks" && argv[i + 1]) args.maxClicks = Number(argv[++i]) || 100;
  }
  if (!args.target) {
    console.error("Usage: node inspect.mjs --target <html-file-or-dir-or-url> [--out <report-dir>] [--no-crawl] [--max-clicks N]");
    process.exit(2);
  }
  const isUrl = /^https?:\/\//i.test(args.target);
  if (!isUrl) args.target = path.resolve(args.target);
  const defaultOut = isUrl
    ? path.resolve("inspection-report")
    : path.join(fs.statSync(args.target).isDirectory() ? args.target : path.dirname(args.target), "inspection-report");
  args.out = path.resolve(args.out || defaultOut);
  args.isUrl = isUrl;
  return args;
}

async function runSingleAudit(page, url, base, shotsDir, opts) {
  const checks = [];
  const shots = [];
  const layoutAudits = [];
  const errors = attachErrorCollectors(page);

  await page.setViewportSize({ width: 1440, height: 900 });
  await page.goto(url, { waitUntil: "load" });
  await waitSettled(page, 240);

  await runCheck(checks, "Desktop (1440×900) render, visibility & hit-targets", async () => {
    const a = await auditLayoutAndVisibility(page, "desktop-1440");
    layoutAudits.push(a);
    assert(a.visibleTextChars > 20, `Blank render (${a.visibleTextChars} chars)`);
    assert(a.horizontalOverflowPx <= 4, `Horizontal overflow: +${a.horizontalOverflowPx}px`);
    assert(a.occludedControls.length === 0, `Occluded controls: ${a.occludedControls.map((c) => c.control).join(", ")}`);
    assert(a.overlappingButtons.length === 0, `Overlapping buttons: ${a.overlappingButtons.map((c) => `${c.a}/${c.b}`).join(", ")}`);
    await page.screenshot({ path: path.join(shotsDir, `${base}-1440.png`) });
    shots.push({ file: `${base}-1440.png`, label: `${base} (1440×900)` });
    return `${a.visibleControlCount} visible controls, ${a.visibleSvgs} SVGs`;
  });

  await runCheck(checks, "Laptop (1280×800) layout & visibility", async () => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await waitSettled(page, 180);
    const a = await auditLayoutAndVisibility(page, "laptop-1280");
    layoutAudits.push(a);
    assert(a.horizontalOverflowPx <= 4, `Horizontal overflow: +${a.horizontalOverflowPx}px`);
    assert(a.occludedControls.length === 0, `Occluded controls: ${a.occludedControls.map((c) => c.control).join(", ")}`);
    assert(a.overlappingButtons.length === 0, `Overlapping buttons: ${a.overlappingButtons.map((c) => `${c.a}/${c.b}`).join(", ")}`);
    return "Clean at 1280×800";
  });

  let crawl = null;
  if (opts.crawl) {
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto(url, { waitUntil: "load" });
    await waitSettled(page, 220);
    crawl = await crawlInteractivePaths(page, errors, {
      maxClicks: opts.maxClicks,
      shotsDir,
      targetId: base,
    });
    if (crawl.crawlerShots.length) shots.push(...crawl.crawlerShots);
    checks.push({
      name: "Layer 2 Exhaustive Crawl — Interactive coverage & state audit",
      status: crawl.deadControls.length === 0 && crawl.subStateFindings.length === 0 ? "PASS" : "FAIL",
      durationMs: 0,
      detail: `${crawl.controlsExercised}/${crawl.controlsDiscovered} controls (${crawl.coveragePct}%), ${crawl.uniqueStatesAudited} states audited, ${crawl.deadControls.length} dead, ${crawl.subStateFindings.length} sub-state issue(s)`,
    });
  }

  const filteredErrors = opts.offline
    ? {
        pageErrors: errors.pageErrors,
        consoleErrors: errors.consoleErrors.filter((m) => !m.includes("ERR_NAME_NOT_RESOLVED")),
        failedRequests: errors.failedRequests.filter((r) => !/^https?:\/\//i.test(r) || !r.includes("ERR_NAME_NOT_RESOLVED")),
      }
    : errors;
  const runtimeErrCount =
    filteredErrors.pageErrors.length + filteredErrors.consoleErrors.length + filteredErrors.failedRequests.length;
  checks.push({
    name: "Zero runtime console/page/network errors",
    status: runtimeErrCount === 0 ? "PASS" : "FAIL",
    durationMs: 0,
    detail: runtimeErrCount === 0 ? "0 errors" : JSON.stringify(filteredErrors),
  });

  const passedChecks = checks.filter((c) => c.status === "PASS").length;
  return {
    id: base,
    name: base,
    file: url,
    status: passedChecks === checks.length ? "PASS" : "FAIL",
    passedChecks,
    totalChecks: checks.length,
    crawl,
    checks,
    shots,
    layoutAudits,
    errors,
  };
}

async function main() {
  const args = parseArgs(process.argv);
  const shotsDir = path.join(args.out, "screenshots");
  fs.mkdirSync(shotsDir, { recursive: true });

  const { browser, executablePath } = await launchBrowser();
  const targets = [];

  try {
    const entries = args.isUrl
      ? [{ url: args.target, base: "live-url" }]
      : fs.statSync(args.target).isDirectory()
        ? fs.readdirSync(args.target)
            .filter((f) => f.endsWith(".html") && !f.includes("report"))
            .sort()
            .map((f) => ({ url: pathToFileURL(path.join(args.target, f)).href, base: path.basename(f, ".html") }))
        : [{ url: pathToFileURL(args.target).href, base: path.basename(args.target, ".html") }];

    for (const item of entries) {
      console.log(`\n🔍 Inspecting ${item.base}...`);
      const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
      const page = await context.newPage();
      const result = await runSingleAudit(page, item.url, item.base, shotsDir, args);
      for (const c of result.checks) {
        console.log(`  [${c.status}] ${c.name} — ${c.detail}`);
      }
      targets.push(result);
      await context.close();
    }
  } finally {
    await browser.close();
  }

  const targetsPassed = targets.filter((t) => t.status === "PASS").length;
  const checksPassed = targets.reduce((acc, t) => acc + t.passedChecks, 0);
  const checksTotal = targets.reduce((acc, t) => acc + t.totalChecks, 0);
  const totalDeadControls = targets.reduce((acc, t) => acc + (t.crawl?.deadControls?.length || 0), 0);
  const totalSubStateIssues = targets.reduce((acc, t) => acc + (t.crawl?.subStateFindings?.length || 0), 0);
  const totalStatesAudited = targets.reduce((acc, t) => acc + (t.crawl?.uniqueStatesAudited || 0), 0);
  const totalDiscovered = targets.reduce((acc, t) => acc + (t.crawl?.controlsDiscovered || 0), 0);
  const totalExercised = targets.reduce((acc, t) => acc + (t.crawl?.controlsExercised || 0), 0);

  const report = {
    timestamp: new Date().toISOString(),
    browserBinary: executablePath,
    overallStatus: targetsPassed === targets.length && targets.length > 0 ? "PASS" : "FAIL",
    targetsPassed,
    targetsTotal: targets.length,
    checksPassed,
    checksTotal,
    totalWarnings: 0,
    crawlSummary: {
      totalControlsDiscovered: totalDiscovered,
      totalControlsExercised: totalExercised,
      overallCoveragePct: totalDiscovered ? Math.round((totalExercised / totalDiscovered) * 100) : 100,
      totalStatesAudited,
      totalDeadControls,
      totalSubStateIssues,
    },
    targets,
  };

  const { jsonPath, htmlPath } = writeReports(args.out, report);
  console.log(
    `\n=== VISUAL INSPECTOR SUMMARY: ${report.overallStatus} (${targetsPassed}/${targets.length} targets, ${checksPassed}/${checksTotal} checks, ${totalExercised}/${totalDiscovered} controls [${report.crawlSummary.overallCoveragePct}%], ${totalStatesAudited} UI states audited, ${totalDeadControls} dead, ${totalSubStateIssues} sub-state issues) ===`
  );
  console.log(`JSON Report : ${jsonPath}`);
  console.log(`HTML Report : ${htmlPath}`);

  process.exit(report.overallStatus === "PASS" ? 0 : 1);
}

main().catch((err) => {
  console.error(err);
  process.exit(2);
});
