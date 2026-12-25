import fs from "node:fs";
import path from "node:path";

export function writeReports(outDir, report) {
  fs.mkdirSync(outDir, { recursive: true });
  const jsonPath = path.join(outDir, "report.json");
  fs.writeFileSync(jsonPath, JSON.stringify(report, null, 2));

  const esc = (s) => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

  const rowsHtml = report.targets.map((t) => {
    const badgeCls = t.status === "PASS" ? "pass" : "fail";
    const checksHtml = t.checks.map((c) => `
      <li class="chk ${c.status.toLowerCase()}">
        <span class="st">${c.status}</span>
        <strong>${esc(c.name)}</strong>
        <span class="dt">${esc(c.detail)}</span>
        <span class="ms">${c.durationMs}ms</span>
      </li>`).join("");

    const warns = [];
    for (const a of (t.layoutAudits || [])) {
      if (a.horizontalOverflowPx > 4) warns.push(`[${a.label}] Horizontal overflow: +${a.horizontalOverflowPx}px`);
      if (a.occludedControls.length) warns.push(`[${a.label}] ${a.occludedControls.length} occluded control(s): ${a.occludedControls.map(x => `${x.control} blocked by ${x.blockedBy}`).join("; ")}`);
      if (a.overlappingButtons.length) warns.push(`[${a.label}] ${a.overlappingButtons.length} overlapping button pair(s): ${a.overlappingButtons.map(x => `${x.a} vs ${x.b} (${x.overlapPct}%)`).join("; ")}`);
      if (a.clippedTextControls.length) warns.push(`[${a.label}] ${a.clippedTextControls.length} clipped control(s): ${a.clippedTextControls.map(x => x.text).join(", ")}`);
    }
    for (const d of (t.crawl?.deadControls || [])) {
      warns.push(`[DEAD CONTROL] "${d.text}" (${d.id || d.sig}): ${d.reason}`);
    }
    for (const f of (t.crawl?.subStateFindings || [])) {
      warns.push(`[SUB-STATE: ${f.state}] ${f.issues.join(" | ")}`);
    }
    const crawlMeta = t.crawl
      ? ` · Crawl: ${t.crawl.controlsExercised}/${t.crawl.controlsDiscovered} (${t.crawl.coveragePct}%) · ${t.crawl.uniqueStatesAudited} states audited`
      : "";
    const errCount = (t.errors?.pageErrors?.length || 0) + (t.errors?.consoleErrors?.length || 0) + (t.errors?.failedRequests?.length || 0);
    const shotsHtml = (t.screenshots || []).map((s) => `
      <figure class="shot">
        <a href="./screenshots/${esc(s.file)}" target="_blank"><img src="./screenshots/${esc(s.file)}" alt="${esc(s.label)}" /></a>
        <figcaption>${esc(s.label)}</figcaption>
      </figure>`).join("");

    return `
      <section class="card ${badgeCls}">
        <div class="card-head">
          <div>
            <h2><span class="pill ${badgeCls}">${t.status}</span> ${esc(t.name)}</h2>
            <div class="meta">${esc(t.file)} · ${t.passedChecks}/${t.totalChecks} checks passed · ${errCount} runtime error(s)${esc(crawlMeta)}</div>
          </div>
          <a class="open-btn" href="../${esc(t.file)}" target="_blank">Open Page ↗</a>
        </div>
        ${errCount ? `<div class="alert err"><strong>Runtime Errors:</strong> ${esc(JSON.stringify(t.errors))}</div>` : ""}
        ${warns.length ? `<div class="alert warn"><strong>Layout / Visibility Warnings (${warns.length}):</strong><ul>${warns.map(w => `<li>${esc(w)}</li>`).join("")}</ul></div>` : `<div class="alert ok">✓ Zero layout overflows, zero occluded buttons, zero button collisions across tested viewports.</div>`}
        <ul class="checks">${checksHtml}</ul>
        ${shotsHtml ? `<div class="shots">${shotsHtml}</div>` : ""}
      </section>`;
  }).join("\n");

  const html = `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Compound Visual Inspector — Playwright Audit Report</title>
<style>
  :root { --bg:#0b1020; --panel:#121a30; --panel2:#182341; --border:#26355a; --text:#e8eefc; --muted:#94a3c4; --green:#10b981; --red:#f43f5e; --amber:#f59e0b; --blue:#38bdf8; }
  * { box-sizing:border-box; }
  body { margin:0; padding:24px; background:var(--bg); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,"Inter","Segoe UI",sans-serif; }
  .wrap { max-width:1280px; margin:0 auto; }
  header { display:flex; justify-content:space-between; align-items:flex-end; flex-wrap:wrap; gap:14px; margin-bottom:20px; border-bottom:1px solid var(--border); padding-bottom:16px; }
  h1 { margin:0 0 6px; font-size:22px; }
  .sub { color:var(--muted); font-size:13px; }
  .summary { display:flex; gap:10px; flex-wrap:wrap; }
  .kpi { background:var(--panel); border:1px solid var(--border); border-radius:10px; padding:10px 14px; min-width:130px; }
  .kpi .k { font-size:11px; color:var(--muted); display:block; }
  .kpi .v { font-size:20px; font-weight:800; font-family:ui-monospace,monospace; }
  .kpi.pass .v { color:var(--green); }
  .kpi.fail .v { color:var(--red); }
  .card { background:var(--panel); border:1px solid var(--border); border-radius:14px; padding:16px 18px; margin-bottom:18px; }
  .card.fail { border-color:rgba(244,63,94,0.6); }
  .card-head { display:flex; justify-content:space-between; align-items:flex-start; gap:12px; margin-bottom:12px; }
  .card h2 { margin:0 0 4px; font-size:16px; display:flex; align-items:center; gap:8px; }
  .meta { font-size:12px; color:var(--muted); font-family:ui-monospace,monospace; }
  .pill { font-size:11px; font-weight:800; padding:2px 8px; border-radius:6px; font-family:ui-monospace,monospace; }
  .pill.pass { background:rgba(16,185,129,0.2); color:var(--green); }
  .pill.fail { background:rgba(244,63,94,0.2); color:var(--red); }
  .open-btn { text-decoration:none; color:var(--blue); border:1px solid var(--border); background:var(--panel2); padding:6px 10px; border-radius:8px; font-size:12px; font-weight:600; white-space:nowrap; }
  .alert { padding:10px 12px; border-radius:10px; font-size:12px; margin-bottom:10px; }
  .alert.ok { background:rgba(16,185,129,0.1); border:1px solid rgba(16,185,129,0.3); color:#6ee7b7; }
  .alert.warn { background:rgba(245,158,11,0.12); border:1px solid rgba(245,158,11,0.4); color:#fcd34d; }
  .alert.err { background:rgba(244,63,94,0.12); border:1px solid rgba(244,63,94,0.45); color:#fda4af; }
  .alert ul { margin:6px 0 0 18px; padding:0; }
  ul.checks { list-style:none; margin:0 0 12px; padding:0; display:grid; grid-template-columns:repeat(auto-fit,minmax(380px,1fr)); gap:6px; }
  li.chk { background:var(--panel2); border:1px solid var(--border); border-radius:8px; padding:7px 10px; font-size:12px; display:flex; align-items:baseline; gap:8px; flex-wrap:wrap; }
  li.chk.fail { border-color:rgba(244,63,94,0.65); background:rgba(244,63,94,0.08); }
  li.chk .st { font-family:ui-monospace,monospace; font-size:10px; font-weight:800; padding:1px 5px; border-radius:4px; }
  li.chk.pass .st { background:rgba(16,185,129,0.2); color:var(--green); }
  li.chk.fail .st { background:rgba(244,63,94,0.25); color:var(--red); }
  li.chk .dt { color:var(--muted); flex:1; min-width:140px; }
  li.chk .ms { color:var(--muted); font-family:ui-monospace,monospace; font-size:10px; }
  .shots { display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:12px; margin-top:10px; }
  figure.shot { margin:0; background:var(--bg); border:1px solid var(--border); border-radius:10px; overflow:hidden; }
  figure.shot img { display:block; width:100%; height:auto; }
  figure.shot figcaption { padding:6px 10px; font-size:11px; color:var(--muted); border-top:1px solid var(--border); }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>🔍 Compound Visual Inspector — Playwright Report</h1>
      <div class="sub">Generated ${esc(report.timestamp)} · Browser: ${esc(report.browserBinary)} · Viewports: 1440×900 &amp; 1280×800</div>
    </div>
    <div class="summary">
      <div class="kpi ${report.overallStatus === "PASS" ? "pass" : "fail"}"><span class="k">Overall Gate</span><span class="v">${report.overallStatus}</span></div>
      <div class="kpi pass"><span class="k">Targets Passed</span><span class="v">${report.targetsPassed}/${report.targetsTotal}</span></div>
      <div class="kpi"><span class="k">Checks Passed</span><span class="v">${report.checksPassed}/${report.checksTotal}</span></div>
      <div class="kpi pass"><span class="k">Crawl Coverage</span><span class="v">${report.crawlSummary ? report.crawlSummary.overallCoveragePct + "%" : "—"}</span></div>
      <div class="kpi"><span class="k">UI States Audited</span><span class="v">${report.crawlSummary ? report.crawlSummary.totalStatesAudited : 0}</span></div>
      <div class="kpi ${report.totalWarnings ? "fail" : "pass"}"><span class="k">Layout / Dead Issues</span><span class="v">${report.totalWarnings + (report.crawlSummary?.totalDeadControls || 0)}</span></div>
    </div>
  </header>
  ${rowsHtml}
</div>
</body>
</html>`;

  const htmlPath = path.join(outDir, "report.html");
  fs.writeFileSync(htmlPath, html);
  return { jsonPath, htmlPath };
}
