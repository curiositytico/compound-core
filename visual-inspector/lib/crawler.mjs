import path from "node:path";
import { auditLayoutAndVisibility, waitSettled } from "./auditor.mjs";

/**
 * Layer 2 — Autonomous Exploratory State Crawler & Exhaustive Interactive Sweeper.
 *
 * - Modal-scope aware: when a drawer/modal/backdrop is open, exercises controls INSIDE
 *   the modal first, then clicks its Close button and verifies it actually closes!
 * - Stable control signatures: ignores toggle prefix flips ("+ " vs "✓ ") so chips
 *   don't loop infinitely.
 * - Per-state layout/occlusion/clipping/overlap auditing across every newly visited state
 *   (including Light Mode, Run #2, Fractal Zoom, Compare Overlay, Onboard, Modals).
 * - Dead/no-op button detection + form input exercising + Interactive Coverage %.
 */
export async function crawlInteractivePaths(page, errors, opts = {}) {
  const {
    maxClicks = 160,
    maxPerStateAudits = 22,
    shotsDir = null,
    targetId = "page",
  } = opts;

  const discovered = new Map();     // sig -> { text, tag, id }
  const exercised = new Set();      // sig
  const deadControls = [];          // { sig, text, id, reason }
  const subStateFindings = [];      // { state, issues[] }
  const auditedStates = new Set();  // shapeKey
  const visitedStateLabels = [];
  const formActions = [];
  const crawlerShots = [];

  let dialogsSeen = 0;
  const dialogHandler = async (d) => {
    dialogsSeen++;
    try { await d.dismiss(); } catch (_) {}
  };
  page.on("dialog", dialogHandler);

  async function snapshotState() {
    return await page.evaluate(() => {
      const root = document.documentElement;
      const body = document.body;
      const html = body ? body.innerHTML : "";
      const txt = body ? body.innerText : "";
      const theme = root.getAttribute("data-theme") || body?.getAttribute("data-theme") || "";
      const bg = body ? window.getComputedStyle(body).backgroundColor : "";
      const svgPaths = document.querySelectorAll("svg path, svg rect, svg circle, svg line").length;

      const isElVis = (el) => {
        const s = window.getComputedStyle(el);
        if (s.display === "none" || s.visibility === "hidden" || parseFloat(s.opacity) < 0.05) return false;
        const r = el.getBoundingClientRect();
        return r.width > 30 && r.height > 30;
      };

      const openOverlays = Array.from(document.querySelectorAll(
        "[role='dialog'].open, .detail-sheet.open, .drawer.open, .drawer-panel, .drawer-backdrop.open, .modal.open, .modal-card, .modal-backdrop.open, .tool-popover, #artifactModal.open, #onboardDrawer.open, #rationale-drawer.open, #score-drawer.open, #drawer-root > div, #popover-root > div"
      )).filter(isElVis);

      const overlayKey = openOverlays
        .map((el) => `${el.tagName}#${el.id}.${String(el.className || "").split(/\s+/).slice(0, 2).join(".")}`)
        .slice(0, 8)
        .join("|");

      let h1 = 5381;
      const step = Math.max(1, Math.floor(html.length / 3000));
      for (let i = 0; i < html.length; i += step) h1 = ((h1 << 5) + h1 + html.charCodeAt(i)) | 0;
      let h2 = 5381;
      for (let i = 0; i < txt.length; i++) h2 = ((h2 << 5) + h2 + txt.charCodeAt(i)) | 0;

      const transforms = Array.from(document.querySelectorAll("[style*='transform'], [style*='scale'], svg"))
        .slice(0, 12)
        .map((el) => el.getAttribute("style") || el.getAttribute("viewBox") || "")
        .join(";");
      const scrolls = Array.from(document.querySelectorAll("*"))
        .filter((el) => el.scrollTop > 0 || el.scrollLeft > 0)
        .slice(0, 8)
        .map((el) => `${el.id || el.className}:${Math.round(el.scrollLeft)},${Math.round(el.scrollTop)}`)
        .join(";");

      const shapeKey = `${theme}|ov:${overlayKey}|len:${Math.round(html.length / 300)}|svg:${svgPaths}`;
      const exactKey = `${theme}|${bg}|h1:${h1}|h2:${h2}|len:${html.length}|svg:${svgPaths}|tr:${transforms}|sc:${scrolls}`;
      return { theme, hasOverlay: openOverlays.length > 0, overlayKey, shapeKey, exactKey, htmlLen: html.length };
    });
  }

  async function discoverControls() {
    return await page.evaluate(() => {
      document.querySelectorAll("[data-crawl-id]").forEach((el) => el.removeAttribute("data-crawl-id"));
      const vw = window.innerWidth;
      const vh = window.innerHeight;

      const isVisible = (el) => {
        const st = window.getComputedStyle(el);
        if (st.display === "none" || st.visibility === "hidden" || parseFloat(st.opacity) < 0.05) return false;
        const r = el.getBoundingClientRect();
        if (r.width < 6 || r.height < 6) return false;
        let p = el.parentElement;
        while (p && p !== document.body) {
          const ps = window.getComputedStyle(p);
          if (ps.display === "none" || ps.visibility === "hidden" || parseFloat(ps.opacity) < 0.05) return false;
          p = p.parentElement;
        }
        return true;
      };

      // Detect topmost active modal/drawer/popover so we never click dimmed background behind backdrop
      const overlayCandidates = Array.from(document.querySelectorAll(
        "[role='dialog'].open, .detail-sheet.open, .tool-popover, .drawer-panel, .modal-card, .drawer.open, .modal.open, #artifactModal.open, #onboardDrawer.open, #rationale-drawer.open, #score-drawer.open, .drawer-backdrop.open, .modal-backdrop.open, #drawer-root > div, #popover-root > div"
      )).filter((el) => {
        if (!isVisible(el)) return false;
        const r = el.getBoundingClientRect();
        return r.width > 100 && r.height > 60;
      });
      // Prefer innermost foreground panel/popover over outer backdrop
      let activeOverlay = null;
      for (const cand of overlayCandidates) {
        if (!activeOverlay || activeOverlay.contains(cand)) activeOverlay = cand;
      }
      const searchRoot = activeOverlay || document;

      const selector = [
        "button:not([disabled])",
        "[role='button']",
        "[data-action]:not([data-action='noop'])",
        "[data-open-nested]",
        "[data-station-id]",
        "[data-artifact-id]",
        "[data-cmp-station]",
        "[data-star]",
        "[data-pick]",
        "[data-launch]",
        "select:not([disabled])",
        "input[type='range']:not([disabled])",
        "input[type='text']:not([disabled])",
        "input:not([type]):not([disabled])",
        "textarea:not([disabled])",
      ].join(", ");

      const seenEls = new Set();
      const els = [];
      for (const el of searchRoot.querySelectorAll(selector)) {
        if (seenEls.has(el)) continue;
        const tag = el.tagName.toLowerCase();
        if (tag === "div" && (el.classList.contains("drawer-overlay") || el.classList.contains("drawer-backdrop"))) continue;
        if (tag === "a" && el.getAttribute("target") === "_blank") continue;
        if (!isVisible(el)) continue;

        seenEls.add(el);
        const r = el.getBoundingClientRect();
        const rawText = (el.innerText || el.getAttribute("aria-label") || el.getAttribute("title") || el.getAttribute("placeholder") || el.id || tag)
          .trim()
          .replace(/\s+/g, " ")
          .slice(0, 48);

        // Normalize text so toggle state prefixes ("+ ", "✓ ", "● ", "○ ", "★1") don't create duplicate signatures
        const normText = rawText
          .replace(/^[+✓✔●○🔒🔓☀☾]\s*/u, "")
          .replace(/★\d+/g, "")
          .replace(/\(\d+\)/g, "(#)")
          .replace(/\s+/g, " ")
          .trim();

        const dataAttrs = Array.from(el.attributes)
          .filter((a) => a.name.startsWith("data-") && a.name !== "data-crawl-id")
          .map((a) => `${a.name}=${a.value}`)
          .sort()
          .join("&");

        // Stable signature: prefer explicit id or data-attrs when unique; otherwise normalized text + parent
        const parentHint = el.closest("[id]")?.id || "";
        const sig = el.id
          ? `${tag}#${el.id}`
          : dataAttrs
            ? `${tag}|${dataAttrs}|${parentHint}`
            : `${tag}|${normText}|${parentHint}`;

        const inModal = !!activeOverlay;
        const isClose = /close|✕|×|exit|stop|← back|⌂ root/i.test(rawText) || /close|exit|back|root/i.test(dataAttrs);
        const isActive = el.classList.contains("active") || el.classList.contains("selected") || el.classList.contains("on") || el.getAttribute("aria-pressed") === "true";
        const isInput = tag === "input" || tag === "textarea" || tag === "select";
        const isDangerousOrLoop = /copy verdict|auto-play|play\/pause|simulate seed/i.test(rawText);

        let visLeft = 0, visTop = 0, visRight = vw, visBottom = vh;
        let anc = el.parentElement;
        while (anc && anc !== document.body && anc !== document.documentElement) {
          const as = window.getComputedStyle(anc);
          if (["hidden", "clip", "auto", "scroll"].includes(as.overflowX)) {
            const ar = anc.getBoundingClientRect();
            visLeft = Math.max(visLeft, ar.left); visRight = Math.min(visRight, ar.right);
          }
          if (["hidden", "clip", "auto", "scroll"].includes(as.overflowY)) {
            const ar = anc.getBoundingClientRect();
            visTop = Math.max(visTop, ar.top); visBottom = Math.min(visBottom, ar.bottom);
          }
          anc = anc.parentElement;
        }
        const cx = r.left + r.width / 2;
        const cy = r.top + r.height / 2;
        const inView = cx >= visLeft + 2 && cx <= visRight - 2 && cy >= visTop + 2 && cy <= visBottom - 2;
        // Skip controls on a transform-panned canvas whose center is currently clipped outside the viewport
        if (!inView && el.closest(".canvas-world, #graphStage, #dagStage")) continue;

        const crawlId = `crawl_${els.length}`;
        el.setAttribute("data-crawl-id", crawlId);

        els.push({
          crawlId,
          sig,
          tag,
          id: el.id || "",
          text: rawText,
          dataAttrs,
          inModal,
          isClose,
          isActive,
          isInput,
          isDangerousOrLoop,
          inView,
          type: el.getAttribute("type") || "",
        });
      }
      return { hasOverlay: !!activeOverlay, els };
    });
  }

  async function auditCurrentSubState(triggerLabel) {
    const snap = await snapshotState();
    if (auditedStates.has(snap.shapeKey) || auditedStates.size >= maxPerStateAudits) return;
    auditedStates.add(snap.shapeKey);
    visitedStateLabels.push(triggerLabel);

    const a = await auditLayoutAndVisibility(page, `state:${triggerLabel}`);
    const issues = [];
    if (a.horizontalOverflowPx > 4) issues.push(`Horizontal overflow +${a.horizontalOverflowPx}px`);
    if (a.occludedControls.length > 0) {
      issues.push(`${a.occludedControls.length} occluded: ${a.occludedControls.slice(0, 4).map(c => `${c.control} blocked by ${c.blockedBy}`).join("; ")}`);
    }
    if (a.overlappingButtons.length > 0) {
      issues.push(`${a.overlappingButtons.length} overlapping buttons: ${a.overlappingButtons.slice(0, 3).map(c => `${c.a} vs ${c.b}`).join("; ")}`);
    }
    if (a.clippedTextControls.length > 0) {
      issues.push(`${a.clippedTextControls.length} clipped: ${a.clippedTextControls.slice(0, 4).map(c => c.text).join(", ")}`);
    }
    if (issues.length) {
      subStateFindings.push({ state: triggerLabel, issues });
    }
  }

  await auditCurrentSubState("initial-crawl-root");

  let clicksDone = 0;
  let lightShotTaken = false;
  let modalExitAttempts = 0;

  while (clicksDone < maxClicks) {
    const { hasOverlay, els: controls } = await discoverControls();
    for (const c of controls) {
      if (!discovered.has(c.sig)) {
        discovered.set(c.sig, { text: c.text, tag: c.tag, id: c.id });
      }
    }

    // If inside an overlay and all inner non-close controls are done, allow clicking Close even if previously clicked!
    let candidates = controls.filter((c) => !exercised.has(c.sig) && !c.isDangerousOrLoop);
    if (hasOverlay && candidates.length === 0) {
      const closeBtn = controls.find((c) => c.isClose);
      if (closeBtn && modalExitAttempts < 3) {
        modalExitAttempts++;
        const preClose = await snapshotState();
        await page.locator(`[data-crawl-id="${closeBtn.crawlId}"]`).first().click({ timeout: 900 }).catch(() => {});
        await waitSettled(page, 80);
        const postClose = await snapshotState();
        if (postClose.hasOverlay && postClose.overlayKey === preClose.overlayKey) {
          deadControls.push({
            sig: closeBtn.sig,
            text: closeBtn.text,
            id: closeBtn.id,
            reason: "Modal/drawer close button clicked but overlay remained open!",
          });
          await page.keyboard.press("Escape");
          await waitSettled(page, 80);
        }
        continue;
      }
      await page.keyboard.press("Escape");
      await waitSettled(page, 80);
      if (modalExitAttempts >= 3) break;
      modalExitAttempts++;
      continue;
    }

    if (candidates.length === 0) break;
    modalExitAttempts = 0;

    candidates.sort((a, b) => {
      const score = (c) => {
        if (c.inModal && c.isInput) return 8;
        if (c.inModal && !c.isClose) return 10;
        if (c.inModal && c.isClose) return 20;
        if (c.isInput && c.inView) return 22;
        if (c.isInput) return 24;
        if (c.inView && !c.isClose && !c.isActive) return 30;
        if (c.inView && !c.isClose) return 40;
        if (c.inView && c.isClose) return 50;
        return 60;
      };
      return score(a) - score(b);
    });

    const target = candidates[0];
    exercised.add(target.sig);
    clicksDone++;

    const loc = page.locator(`[data-crawl-id="${target.crawlId}"]`).first();
    const pre = await snapshotState();
    const errBefore = errors.pageErrors.length + errors.consoleErrors.length;

    try {
      if (target.isInput) {
        if (target.tag === "select") {
          const optCount = await loc.locator("option").count();
          if (optCount > 1) {
            await loc.selectOption({ index: 1 }, { timeout: 900 });
            formActions.push(`select(${target.text})`);
          }
        } else if (target.type === "range") {
          await loc.evaluate((el) => {
            const next = Number(el.value) === Number(el.max) ? Number(el.min) : Number(el.max);
            el.value = String(next);
            el.dispatchEvent(new Event("input", { bubbles: true }));
            el.dispatchEvent(new Event("change", { bubbles: true }));
          });
          formActions.push(`range(${target.text})`);
        } else {
          await loc.scrollIntoViewIfNeeded({ timeout: 800 }).catch(() => {});
          await loc.fill("Audit circuit-breaker metrics & SLA pricing table", { timeout: 900 });
          formActions.push(`input(${target.text})`);
        }
        await waitSettled(page, 45);
      } else {
        // If clicking a submit / Pin / Spawn button paired with an empty text input, populate it first!
        await loc.evaluate((el) => {
          const group = el.closest("form") || el.closest(".pin-input-group, .pin-box, .seed-bar, .seed-ribbon");
          if (group && (el.getAttribute("type") === "submit" || el.tagName === "BUTTON")) {
            const inp = group.querySelector("input[type='text'], input:not([type]), textarea");
            if (inp && !inp.value.trim()) {
              inp.value = "Verified via Visual Inspector crawler";
              inp.dispatchEvent(new Event("input", { bubbles: true }));
            }
          }
        }).catch(() => {});
        // Avoid browser scrollIntoView distorting transform-panned spatial canvases; wait if canvas is gliding
        const onTransformedCanvas = await loc.evaluate((el) => !!el.closest(".canvas-world, #graphStage, #dagStage")).catch(() => false);
        if (onTransformedCanvas) {
          await waitSettled(page, 280);
          // Re-verify the node did not glide outside its canvas viewport during smooth pan animation
          const stillOnCanvas = await loc.evaluate((el) => {
            const vp = el.closest(".canvas-viewport, #graphViewport, #dagScroll");
            if (!vp) return true;
            const r = el.getBoundingClientRect();
            const vr = vp.getBoundingClientRect();
            const cx = r.left + r.width / 2;
            const cy = r.top + r.height / 2;
            return cx >= vr.left + 4 && cx <= vr.right - 4 && cy >= vr.top + 4 && cy <= vr.bottom - 4;
          }).catch(() => false);
          if (!stillOnCanvas) continue;
        } else {
          await loc.scrollIntoViewIfNeeded({ timeout: 800 }).catch(() => {});
        }
        await loc.click({ timeout: 900 });
        await waitSettled(page, 80);

        let post = await snapshotState();
        // Wait for slide-in / fade-out modal transitions to settle before auditing or clicking next!
        if (post.hasOverlay !== pre.hasOverlay || post.overlayKey !== pre.overlayKey) {
          await waitSettled(page, 280);
          post = await snapshotState();
        }

        if (!lightShotTaken && shotsDir && post.theme === "light") {
          lightShotTaken = true;
          const fname = `${targetId}-light-crawl.png`;
          await page.screenshot({ path: path.join(shotsDir, fname), fullPage: false });
          crawlerShots.push({ file: fname, label: `${targetId} — Light Theme (Crawler Verified)` });
        }

        const changed = post.exactKey !== pre.exactKey || dialogsSeen > 0;
        const looksIdempotent = /reset|fit|clear|collapse|expand|root|back/i.test(target.text);
        if (!changed && !target.isActive && !looksIdempotent && target.tag === "button") {
          await waitSettled(page, 80);
          const post2 = await snapshotState();
          if (post2.exactKey === pre.exactKey) {
            deadControls.push({
              sig: target.sig,
              text: target.text,
              id: target.id,
              reason: "Click succeeded but produced zero observable DOM, text, SVG, style, or scroll change",
            });
          }
        }

        if (post.shapeKey !== pre.shapeKey) {
          await auditCurrentSubState(target.text || target.id || target.sig);
        }
      }
    } catch (err) {
      const msg = String(err.message || err);
      if (msg.includes("intercepts pointer events")) {
        subStateFindings.push({
          state: `clicking "${target.text}"`,
          issues: [`Click intercepted: ${msg.split("\n").find((l) => l.includes("intercepts pointer events"))?.trim() || msg.slice(0, 140)}`],
        });
      }
    }

    const errAfter = errors.pageErrors.length + errors.consoleErrors.length;
    if (errAfter > errBefore) {
      subStateFindings.push({
        state: `after clicking "${target.text}"`,
        issues: [`Triggered ${errAfter - errBefore} runtime error(s)`],
      });
    }
  }

  const stopBtn = page.locator("button", { hasText: /⏸|Pause|✕ Stop/i }).first();
  if ((await stopBtn.count()) > 0 && (await stopBtn.isVisible())) {
    await stopBtn.click().catch(() => {});
  }

  page.off("dialog", dialogHandler);
  await page.evaluate(() => {
    document.querySelectorAll("[data-crawl-id]").forEach((el) => el.removeAttribute("data-crawl-id"));
  }).catch(() => {});

  const totalDiscovered = discovered.size;
  const totalExercised = Array.from(exercised).filter((s) => discovered.has(s)).length;
  const coveragePct = totalDiscovered > 0 ? Math.round((totalExercised / totalDiscovered) * 100) : 100;

  return {
    controlsDiscovered: totalDiscovered,
    controlsExercised: totalExercised,
    coveragePct,
    clicksExecuted: clicksDone,
    uniqueStatesAudited: auditedStates.size,
    visitedStateLabels: visitedStateLabels.slice(0, 24),
    formsExercised: formActions.length,
    deadControls,
    subStateFindings,
    crawlerShots,
  };
}
