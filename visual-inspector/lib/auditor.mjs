import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));

function loadChromium() {
  const pkgCandidates = [
    process.env.COMPOUND_PLAYWRIGHT_DIR ? path.join(process.env.COMPOUND_PLAYWRIGHT_DIR, "package.json") : "",
    path.resolve(__dirname, "../package.json"),
  ].filter(Boolean);

  for (const pkg of pkgCandidates) {
    if (fs.existsSync(pkg)) {
      try {
        const req = createRequire(pkg);
        return req("playwright-core").chromium;
      } catch (_) {}
    }
  }
  throw new Error("playwright-core not found. Run `npm install` inside compound-core/visual-inspector/.");
}

export function findChromiumExecutable() {
  const home = os.homedir();
  const candidates = [
    process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    path.join(home, "Library/Caches/ms-playwright/chromium_headless_shell-1217/chrome-headless-shell-mac-arm64/chrome-headless-shell"),
    path.join(home, "Library/Caches/ms-playwright/chromium-1217/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"),
    path.join(home, "Library/Caches/ms-playwright/chromium_headless_shell-1208/chrome-headless-shell-mac-arm64/chrome-headless-shell"),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ].filter(Boolean);

  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  throw new Error("No Chromium/Chrome executable found. Set PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH.");
}

export async function launchBrowser() {
  const chromium = loadChromium();
  const executablePath = findChromiumExecutable();
  const browser = await chromium.launch({
    executablePath,
    headless: true,
    args: ["--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage"],
  });
  return { browser, executablePath };
}

export function attachErrorCollectors(page) {
  const errors = { pageErrors: [], consoleErrors: [], failedRequests: [] };
  page.on("pageerror", (err) => errors.pageErrors.push(String(err)));
  page.on("console", (msg) => {
    if (msg.type() === "error") errors.consoleErrors.push(msg.text());
  });
  page.on("requestfailed", (req) => {
    errors.failedRequests.push(`${req.url()} (${req.failure()?.errorText || "failed"})`);
  });
  return errors;
}

/**
 * Reusable generic visual/DOM/layout/hit-target integrity audit for ANY HTML page.
 */
export async function auditLayoutAndVisibility(page, label = "initial") {
  return await page.evaluate((lbl) => {
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const docEl = document.documentElement;
    const body = document.body;

    const visibleText = (body?.innerText || "").trim();
    const horizontalOverflowPx = Math.max(0, Math.round(docEl.scrollWidth - vw));
    const svgs = Array.from(document.querySelectorAll("svg"));
    const visibleSvgs = svgs.filter((s) => {
      const r = s.getBoundingClientRect();
      return r.width > 10 && r.height > 10;
    });

    const isVisibleEl = (el) => {
      const style = window.getComputedStyle(el);
      if (style.display === "none" || style.visibility === "hidden" || parseFloat(style.opacity) < 0.05) return false;
      const r = el.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) return false;
      // Check ancestor overflow/opacity collapse
      let p = el.parentElement;
      while (p && p !== document.body) {
        const ps = window.getComputedStyle(p);
        if (ps.display === "none" || ps.visibility === "hidden" || parseFloat(ps.opacity) < 0.05) return false;
        p = p.parentElement;
      }
      return true;
    };

    const OVERLAY_SEL = [
      "[role='dialog'].open",
      ".detail-sheet.open",
      ".sheet-backdrop.open",
      ".drawer.open",
      ".drawer-panel",
      ".drawer-backdrop.open",
      ".modal.open",
      ".modal-card",
      ".modal-backdrop.open",
      ".tool-popover",
      "#artifactModal.open",
      "#onboardDrawer.open",
      "#rationale-drawer.open",
      "#score-drawer.open",
      "#drawer-root > div",
      "#popover-root > div",
    ].join(", ");

    const activeOverlays = Array.from(document.querySelectorAll(OVERLAY_SEL)).filter((el) => {
      if (!isVisibleEl(el)) return false;
      const r = el.getBoundingClientRect();
      return r.width > 100 && r.height > 60;
    });
    const hasOpenOverlay = activeOverlays.length > 0;
    const isInOpenOverlay = (el) => activeOverlays.some((ov) => ov.contains(el));

    const controls = Array.from(document.querySelectorAll("button, a[href], [role='button'], select, input:not([type='hidden']), textarea"));
    const visibleControls = [];
    const occludedControls = [];
    const clippedTextControls = [];
    const tinyControls = [];

    for (const el of controls) {
      if (!isVisibleEl(el)) continue;
      const inOverlay = isInOpenOverlay(el);
      // When a foreground modal/drawer/popover is open, background elements behind the backdrop are intentionally inert
      if (hasOpenOverlay && !inOverlay) continue;
      const r = el.getBoundingClientRect();
      const txt = (el.innerText || el.getAttribute("aria-label") || el.getAttribute("title") || el.getAttribute("placeholder") || el.id || el.tagName).trim().replace(/\s+/g, " ").slice(0, 48);
      // Intersect element rect with viewport AND any scrollable/clipping ancestor containers
      let visLeft = 0, visTop = 0, visRight = vw, visBottom = vh;
      let anc = el.parentElement;
      while (anc && anc !== document.body && anc !== document.documentElement) {
        const as = window.getComputedStyle(anc);
        const clipX = ["hidden", "clip", "auto", "scroll"].includes(as.overflowX);
        const clipY = ["hidden", "clip", "auto", "scroll"].includes(as.overflowY);
        if (clipX || clipY) {
          const ar = anc.getBoundingClientRect();
          if (clipX) { visLeft = Math.max(visLeft, ar.left); visRight = Math.min(visRight, ar.right); }
          if (clipY) { visTop = Math.max(visTop, ar.top); visBottom = Math.min(visBottom, ar.bottom); }
        }
        anc = anc.parentElement;
      }
      const cLeft = Math.max(r.left, visLeft);
      const cTop = Math.max(r.top, visTop);
      const cRight = Math.min(r.right, visRight);
      const cBottom = Math.min(r.bottom, visBottom);
      const inViewport = (cRight - cLeft) > 8 && (cBottom - cTop) > 8;
      visibleControls.push({ tag: el.tagName, id: el.id || "", text: txt, w: Math.round(cRight - cLeft), h: Math.round(cBottom - cTop), x: Math.round(cLeft), y: Math.round(cTop), inViewport, inOverlay });

      // Detect header/topbar controls clipped past the right edge of the viewport
      if (el.closest("header, .topbar, .studio-header") && r.right > vw + 2) {
        clippedTextControls.push({ text: `[HEADER CLIPPED] ${txt}`, scrollWidth: Math.round(r.right), clientWidth: vw });
      }

      if (inViewport && (r.width < 14 || r.height < 14)) {
        tinyControls.push({ text: txt, w: Math.round(r.width), h: Math.round(r.height) });
      }

      if (inViewport && !el.disabled) {
        const cx = Math.min(cRight - 2, Math.max(cLeft + 2, (cLeft + cRight) / 2));
        const cy = Math.min(cBottom - 2, Math.max(cTop + 2, (cTop + cBottom) / 2));
        const topEl = document.elementFromPoint(cx, cy);
        if (topEl && topEl !== el && !el.contains(topEl) && !topEl.contains(el)) {
          // Check if topEl is actually inside a sibling scroll container or modal legitimately covering background
          const topStyle = window.getComputedStyle(topEl);
          const isModalCover = !!topEl.closest(".modal, .drawer, .backdrop, .drawer-backdrop, .overlay, [role='dialog']");
          const elInModal = !!el.closest(".modal, .drawer, [role='dialog']");
          if (!isModalCover || elInModal) {
            occludedControls.push({
              control: txt,
              controlId: el.id || "",
              blockedBy: `${topEl.tagName.toLowerCase()}${topEl.id ? "#" + topEl.id : ""}${topEl.className && typeof topEl.className === "string" ? "." + topEl.className.trim().split(/\s+/).slice(0, 2).join(".") : ""}`,
              zIndex: topStyle.zIndex,
            });
          }
        }
      }

      // Check severe horizontal text clipping on buttons without ellipsis
      if (inViewport && (el.tagName === "BUTTON" || el.tagName === "A") && r.width > 20) {
        const st = window.getComputedStyle(el);
        const ovx = st.overflowX;
        const ell = st.textOverflow === "ellipsis";
        if ((ovx === "hidden" || ovx === "clip") && !ell && el.scrollWidth > el.clientWidth + 12) {
          clippedTextControls.push({
            text: txt,
            scrollWidth: el.scrollWidth,
            clientWidth: el.clientWidth,
          });
        }
      }
    }

    // Sibling interactive button overlap detector (within viewport, active plane only)
    const inVpBtns = visibleControls.filter((c) => c.inViewport && c.tag === "BUTTON");
    const overlappingButtons = [];
    for (let i = 0; i < inVpBtns.length; i++) {
      for (let j = i + 1; j < inVpBtns.length; j++) {
        const a = inVpBtns[i], b = inVpBtns[j];
        const ox = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
        const oy = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
        const inter = ox * oy;
        const minArea = Math.min(a.w * a.h, b.w * b.h);
        if (minArea > 0 && inter / minArea > 0.28) {
          overlappingButtons.push({ a: a.text, b: b.text, overlapPct: Math.round((inter / minArea) * 100) });
        }
      }
    }

    return {
      label: lbl,
      viewport: { width: vw, height: vh },
      hasCommodityDemo: typeof window.COMMODITY_DEMO === "object" && window.COMMODITY_DEMO !== null,
      visibleTextChars: visibleText.length,
      horizontalOverflowPx,
      totalSvgs: svgs.length,
      visibleSvgs: visibleSvgs.length,
      visibleControlCount: visibleControls.length,
      inViewportControlCount: visibleControls.filter((c) => c.inViewport).length,
      occludedControls: occludedControls.slice(0, 12),
      clippedTextControls: clippedTextControls.slice(0, 12),
      overlappingButtons: overlappingButtons.slice(0, 12),
      tinyControls: tinyControls.slice(0, 12),
    };
  }, label);
}

/**
 * Helper to execute an assertion step cleanly with structured pass/fail telemetry.
 */
export async function runCheck(checks, name, fn) {
  const t0 = Date.now();
  try {
    const detail = await fn();
    checks.push({ name, status: "PASS", durationMs: Date.now() - t0, detail: detail || "ok" });
    return true;
  } catch (err) {
    checks.push({ name, status: "FAIL", durationMs: Date.now() - t0, detail: String(err.message || err) });
    return false;
  }
}

export function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

export async function waitSettled(page, ms = 180) {
  await page.waitForTimeout(ms);
}

export async function safeClick(page, locator, desc) {
  const el = typeof locator === "string" ? page.locator(locator).first() : locator.first();
  const count = await el.count();
  assert(count > 0, `Element not found for click: ${desc} (${locator})`);
  const vis = await el.isVisible();
  assert(vis, `Element not visible for click: ${desc} (${locator})`);
  await el.click({ timeout: 4000 });
  await waitSettled(page, 180);
  return el;
}

export async function checkThemeToggle(page, btnSelector) {
  const beforeTheme = await page.evaluate(() => ({
    attr: document.documentElement.getAttribute("data-theme") || document.body.getAttribute("data-theme") || "",
    bg: window.getComputedStyle(document.body).backgroundColor,
    cls: document.documentElement.className + " " + document.body.className,
  }));
  await safeClick(page, btnSelector, "Theme toggle button");
  const afterTheme = await page.evaluate(() => ({
    attr: document.documentElement.getAttribute("data-theme") || document.body.getAttribute("data-theme") || "",
    bg: window.getComputedStyle(document.body).backgroundColor,
    cls: document.documentElement.className + " " + document.body.className,
  }));
  assert(
    beforeTheme.attr !== afterTheme.attr || beforeTheme.bg !== afterTheme.bg || beforeTheme.cls !== afterTheme.cls,
    `Theme did not visibly change (before=${JSON.stringify(beforeTheme)}, after=${JSON.stringify(afterTheme)})`
  );
  // Toggle back to original theme
  await safeClick(page, btnSelector, "Theme toggle back");
  return `Toggled cleanly (${beforeTheme.attr || beforeTheme.bg} ↔ ${afterTheme.attr || afterTheme.bg})`;
}
