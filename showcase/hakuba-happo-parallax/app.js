(() => {
  const cfg = window.PARALLAX_CONFIG || {};
  const params = new URLSearchParams(window.location.search);
  const screenshotMode = params.get("screenshot") === "1";
  const cinemaMode = params.get("cinema") === "1";
  const reducedMotionParam = params.get("reducedMotion") === "1";
  const pParam = params.get("p");

  if (screenshotMode) {
    document.body.classList.add("is-screenshot");
  }
  if (cinemaMode) {
    document.body.classList.add("is-cinema");
  }

  const mqlReduced = window.matchMedia("(prefers-reduced-motion: reduce)");
  const mqlCoarse = window.matchMedia("(pointer: coarse)");

  const isReducedMotion = () => reducedMotionParam || mqlReduced.matches;
  const allowPointerParallax = () => !screenshotMode && !isReducedMotion() && !mqlCoarse.matches;

  const loaderEl = document.getElementById("stage-loader");
  const headerEl = document.getElementById("corner-header");
  const railEl = document.getElementById("chapter-rail");
  const railDots = Array.from(document.querySelectorAll(".chapter-dot"));
  const brandBtn = document.getElementById("brand-home");
  const backToStartBtn = document.getElementById("back-to-start");
  const coverWrapEl = document.getElementById("cover-title-wrap");
  const washDark = document.getElementById("wash-dark");
  const washSky = document.getElementById("wash-sky");

  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const invLerp = (a, b, v) => clamp((v - a) / (b - a), 0, 1);
  const smoothstep = (t) => {
    const c = clamp(t, 0, 1);
    return c * c * (3 - 2 * c);
  };

  const scenesCfg = Array.isArray(cfg.scenes) ? cfg.scenes : [];
  const wipesCfg = Array.isArray(cfg.wipes) ? cfg.wipes : [];
  const keyboardStops = Array.isArray(cfg.keyboardStops)
    ? cfg.keyboardStops
    : [0.0, 0.08, 0.27, 0.52, 0.73, 0.96];
  const headerShowP = typeof cfg.headerShowThreshold === "number" ? cfg.headerShowThreshold : 0.035;
  const lightNavP = typeof cfg.lightNavThreshold === "number" ? cfg.lightNavThreshold : 0.41;
  const coverFadeRange = Array.isArray(cfg.coverFadeRange) ? cfg.coverFadeRange : [0.02, 0.068];
  const railThresholds = Array.isArray(cfg.railThresholds)
    ? cfg.railThresholds
    : [0.18, 0.41, 0.63, 0.84];

  const sceneRefs = scenesCfg.map((s) => ({
    cfg: s,
    el: document.getElementById(s.id),
    copyEl: s.copy && s.copy.id ? document.getElementById(s.copy.id) : null,
    layers: (s.layers || []).map((l) => ({
      cfg: l,
      el: document.getElementById(l.id),
    })),
  }));

  const wipeRefs = wipesCfg.map((w) => ({
    cfg: w,
    el: w.id ? document.getElementById(w.id) : null,
    leftEl: w.leftId ? document.getElementById(w.leftId) : null,
    rightEl: w.rightId ? document.getElementById(w.rightId) : null,
  }));

  let targetP = pParam !== null ? clamp(parseFloat(pParam) || 0, 0, 1) : 0;
  let currentP = targetP;
  let pointerX = 0;
  let pointerY = 0;
  let targetPointerX = 0;
  let targetPointerY = 0;
  let rafId = 0;

  function setVisible(el, active) {
    if (!el) return;
    if (active) {
      if (!el.classList.contains("is-active")) el.classList.add("is-active");
    } else {
      if (el.classList.contains("is-active")) el.classList.remove("is-active");
      el.style.willChange = "auto";
      el.style.clipPath = "none";
      if (el.style.filter && el.style.filter !== "none") el.style.filter = "none";
    }
  }

  function setLayerTransform(el, txPct, tyPct, scale = 1, active = true) {
    if (!el) return;
    if (!active) {
      el.style.visibility = "hidden";
      el.style.willChange = "auto";
      el.style.filter = "none";
      return;
    }
    el.style.visibility = "visible";
    el.style.willChange = "transform";
    el.style.transform = `translate3d(${txPct.toFixed(3)}%, ${tyPct.toFixed(3)}%, 0) scale(${scale.toFixed(4)})`;
  }

  function setCopyState(el, opacity, yOffsetPx = 0) {
    if (!el) return;
    const vis = opacity > 0.01;
    const tx = el.classList.contains("beat-copy--top-center") ? "-50%" : "0";
    el.classList.toggle("is-active", vis);
    el.setAttribute("aria-hidden", vis ? "false" : "true");
    el.style.opacity = vis ? opacity.toFixed(3) : "0";
    el.style.transform = vis
      ? `translate3d(${tx}, ${yOffsetPx.toFixed(1)}px, 0)`
      : `translate3d(${tx}, 14px, 0)`;
  }

  function computeWindowOpacity(p, copyCfg) {
    const fi = copyCfg.fadeIn || [0, 0.02];
    const fo = copyCfg.fadeOut;
    if (p < fi[0]) return 0;
    if (fo && p > fo[1]) return 0;
    if (p < fi[1]) return smoothstep(invLerp(fi[0], fi[1], p));
    if (fo && p > fo[0]) return 1 - smoothstep(invLerp(fo[0], fo[1], p));
    return 1;
  }

  function updateRail(p, visible) {
    if (!railEl) return;
    railEl.classList.toggle("is-visible", visible);
    if (visible) {
      railEl.removeAttribute("inert");
    } else {
      railEl.setAttribute("inert", "");
    }
    let activeIdx = railThresholds.length;
    for (let i = 0; i < railThresholds.length; i++) {
      if (p < railThresholds[i]) {
        activeIdx = i;
        break;
      }
    }
    railDots.forEach((dot, idx) => {
      const isCurr = idx === activeIdx;
      dot.classList.toggle("is-active", isCurr);
      if (isCurr) dot.setAttribute("aria-current", "step");
      else dot.removeAttribute("aria-current");
    });
  }

  function evaluateWipes(p) {
    const sceneClips = {};
    for (const ref of wipeRefs) {
      const w = ref.cfg;
      const active = p >= w.startP && p <= w.endP;
      if (w.type === "wings") {
        setVisible(ref.leftEl, active);
        setVisible(ref.rightEl, active);
        if (active && ref.leftEl && ref.rightEl) {
          const tw = invLerp(w.startP, w.endP, p);
          const spread = typeof w.txSpread === "number" ? w.txSpread : 36;
          const maxScaleX = typeof w.maxScaleX === "number" ? w.maxScaleX : 2.22;
          let leftTx, rightTx, scaleX;
          if (tw <= 0.5) {
            const u = smoothstep(tw / 0.5);
            leftTx = lerp(-spread, 0, u);
            rightTx = lerp(spread, 0, u);
            scaleX = lerp(1.0, maxScaleX, u);
          } else {
            const u = smoothstep((tw - 0.5) / 0.5);
            leftTx = lerp(0, -spread, u);
            rightTx = lerp(0, spread, u);
            scaleX = lerp(maxScaleX, 1.0, u);
          }
          ref.leftEl.style.willChange = "transform";
          ref.rightEl.style.willChange = "transform";
          ref.leftEl.style.transform = `translate3d(${leftTx.toFixed(3)}%, 0, 0) scaleX(${scaleX.toFixed(4)})`;
          ref.rightEl.style.transform = `translate3d(${rightTx.toFixed(3)}%, 0, 0) scaleX(${scaleX.toFixed(4)})`;
        }
        continue;
      }

      setVisible(ref.el, active);
      if (active && ref.el) {
        const tw = invLerp(w.startP, w.endP, p);
        if (w.type === "vertical") {
          const [ty0, ty1] = w.ty || [70.0, -70.0];
          const tyPct = lerp(ty0, ty1, tw);
          ref.el.style.willChange = "transform";
          ref.el.style.transform = `translate3d(0, ${tyPct.toFixed(3)}%, 0)`;
          if (w.targetSceneId) {
            const seamY = clamp((w.seamOffset ?? 50.11) + tyPct, 0, 100);
            sceneClips[w.targetSceneId] = `inset(${seamY.toFixed(3)}% 0 0 0)`;
          }
        } else {
          const [tx0, tx1] = w.tx || [67.5, -67.5];
          const txPct = lerp(tx0, tx1, tw);
          ref.el.style.willChange = "transform";
          ref.el.style.transform = `translate3d(${txPct.toFixed(3)}%, 0, 0)`;
          if (w.targetSceneId) {
            const seamX = clamp((w.seamOffset ?? 50.0) + txPct, 0, 100);
            sceneClips[w.targetSceneId] = `inset(0 0 0 ${seamX.toFixed(3)}%)`;
          }
        }
      }
    }
    return sceneClips;
  }

  function render(p) {
    const rm = isReducedMotion();
    const px = allowPointerParallax() ? pointerX : 0;
    const py = allowPointerParallax() ? pointerY : 0;

    const headerVisible = p >= headerShowP;
    if (headerEl) {
      headerEl.classList.toggle("is-visible", headerVisible);
      if (headerVisible) headerEl.removeAttribute("inert");
      else headerEl.setAttribute("inert", "");
      const lightNav = p >= lightNavP;
      headerEl.classList.toggle("is-light-nav", lightNav);
      if (brandBtn) brandBtn.classList.toggle("is-light", lightNav);
    }
    updateRail(p, headerVisible);

    const sceneClips = evaluateWipes(p);
    let maxDarkWash = 0;
    let maxSkyWash = 0;

    for (let sIdx = 0; sIdx < sceneRefs.length; sIdx++) {
      const ref = sceneRefs[sIdx];
      const sc = ref.cfg;
      const isLast = sIdx === sceneRefs.length - 1;
      const active = isLast
        ? p >= sc.startP
        : sc.inclusiveEnd
        ? p >= sc.startP && p <= sc.endP
        : p >= sc.startP && p < sc.endP;

      setVisible(ref.el, active);

      if (active) {
        if (ref.el) {
          ref.el.style.clipPath = sceneClips[sc.id] || "none";
        }
        const tScene = invLerp(sc.startP, sc.endP, p);

        if (sIdx === 0 && coverWrapEl) {
          const coverOp = p <= coverFadeRange[0]
            ? 1
            : 1 - smoothstep(invLerp(coverFadeRange[0], coverFadeRange[1], p));
          if (coverOp > 0.01) {
            coverWrapEl.style.visibility = "visible";
            coverWrapEl.style.opacity = coverOp.toFixed(3);
            const titleTy = rm ? 0 : lerp(0, -4.5, invLerp(0, coverFadeRange[1], p)) + py * 0.45;
            const titleTx = rm ? 0 : px * 0.55;
            coverWrapEl.style.transform = `translate3d(${titleTx.toFixed(3)}%, ${titleTy.toFixed(3)}%, 0)`;
            coverWrapEl.setAttribute("aria-hidden", "false");
          } else {
            coverWrapEl.style.visibility = "hidden";
            coverWrapEl.style.opacity = "0";
            coverWrapEl.setAttribute("aria-hidden", "true");
          }
        }

        for (const lRef of ref.layers) {
          const lc = lRef.cfg;
          if (typeof lc.hideAtP === "number" && p >= lc.hideAtP) {
            setLayerTransform(lRef.el, 0, 0, 1, false);
            continue;
          }
          const spanEnd = typeof lc.hideAtP === "number" ? lc.hideAtP : sc.endP;
          const tRaw = invLerp(sc.startP, spanEnd, p);
          const tLayer = lc.ease === "smoothstep" ? smoothstep(tRaw) : (lc.useSceneT === false ? tRaw : tScene);

          const ptrXScale = Array.isArray(lc.ptr) ? lc.ptr[0] : 0;
          const ptrYScale = Array.isArray(lc.ptr) ? lc.ptr[1] : 0;
          const clampX = Array.isArray(lc.ptr) ? lc.ptr[2] : null;
          const clampY = Array.isArray(lc.ptr) ? lc.ptr[3] : null;

          let dpX = px * ptrXScale;
          let dpY = py * ptrYScale;
          if (clampX === "pos") dpX = Math.max(0, dpX);
          else if (clampX === "neg") dpX = Math.min(0, dpX);
          if (clampY === "pos") dpY = Math.max(0, dpY);
          else if (clampY === "neg") dpY = Math.min(0, dpY);

          const txBase = lc.tx ? lerp(lc.tx[0], lc.tx[1], tLayer) : 0;
          const tyBase = lc.ty ? lerp(lc.ty[0], lc.ty[1], tLayer) : 0;
          const scRm = typeof lc.rmScale === "number" ? lc.rmScale : (lc.scale ? lc.scale[0] : 1);
          const scVal = rm ? scRm : (lc.scale ? lerp(lc.scale[0], lc.scale[1], tLayer) : 1);
          const txVal = (rm ? 0 : txBase) + dpX;
          const tyVal = (rm ? 0 : tyBase) + dpY;

          setLayerTransform(lRef.el, txVal, tyVal, scVal, true);

          if (lRef.el && lc.blur) {
            const [bStart, bEnd, bPx] = lc.blur;
            if (!rm && p < bEnd) {
              const blurVal = lerp(bPx, 0, smoothstep(invLerp(bStart, bEnd, p)));
              lRef.el.style.filter = blurVal >= 0.15 ? `blur(${blurVal.toFixed(2)}px)` : "none";
            } else {
              lRef.el.style.filter = "none";
            }
          }
        }

        if (ref.copyEl && sc.copy) {
          const cOp = computeWindowOpacity(p, sc.copy);
          setCopyState(ref.copyEl, cOp, rm ? 0 : (1 - cOp) * 10);
          if (sc.copy.wash === "dark") maxDarkWash = Math.max(maxDarkWash, cOp);
          else if (sc.copy.wash === "sky") maxSkyWash = Math.max(maxSkyWash, cOp);
        }
      } else {
        for (const lRef of ref.layers) {
          setLayerTransform(lRef.el, 0, 0, 1, false);
        }
        setCopyState(ref.copyEl, 0);
      }
    }

    if (washDark) washDark.style.opacity = maxDarkWash.toFixed(3);
    if (washSky) washSky.style.opacity = maxSkyWash.toFixed(3);
  }

  function getScrollProgress() {
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    return clamp(window.scrollY / maxScroll, 0, 1);
  }

  function tick() {
    rafId = 0;
    const rm = isReducedMotion() || screenshotMode;
    if (rm) {
      currentP = targetP;
      pointerX = 0;
      pointerY = 0;
    } else {
      currentP += (targetP - currentP) * 0.16;
      pointerX += (targetPointerX - pointerX) * 0.12;
      pointerY += (targetPointerY - pointerY) * 0.12;
    }

    render(currentP);

    const stillMoving =
      !rm &&
      (Math.abs(targetP - currentP) > 0.0003 ||
        Math.abs(targetPointerX - pointerX) > 0.002 ||
        Math.abs(targetPointerY - pointerY) > 0.002);
    if (stillMoving) {
      rafId = window.requestAnimationFrame(tick);
    }
  }

  function scheduleRender() {
    if (!rafId) rafId = window.requestAnimationFrame(tick);
  }

  function scrollToProgress(p, instant = false) {
    const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
    const y = Math.round(clamp(p, 0, 1) * maxScroll);
    window.scrollTo({ top: y, behavior: instant || isReducedMotion() ? "auto" : "smooth" });
  }

  window.addEventListener(
    "scroll",
    () => {
      targetP = getScrollProgress();
      scheduleRender();
    },
    { passive: true }
  );

  window.addEventListener(
    "pointermove",
    (e) => {
      if (!allowPointerParallax()) return;
      targetPointerX = (e.clientX / window.innerWidth - 0.5) * 2;
      targetPointerY = (e.clientY / window.innerHeight - 0.5) * 2;
      scheduleRender();
    },
    { passive: true }
  );

  window.addEventListener("resize", () => {
    render(currentP);
  });

  window.addEventListener("keydown", (e) => {
    if (document.querySelector("dialog[open]")) return;
    const tag = e.target && e.target.tagName ? e.target.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "textarea" || tag === "select") return;

    const p = getScrollProgress();
    if (e.key === "ArrowDown" || e.key === "PageDown") {
      const next = keyboardStops.find((s) => s > p + 0.025);
      if (next !== undefined) {
        e.preventDefault();
        scrollToProgress(next, false);
      }
    } else if (e.key === "ArrowUp" || e.key === "PageUp") {
      const prev = [...keyboardStops].reverse().find((s) => s < p - 0.025);
      if (prev !== undefined) {
        e.preventDefault();
        scrollToProgress(prev, false);
      }
    } else if (e.key === "Home") {
      e.preventDefault();
      scrollToProgress(0, false);
    } else if (e.key === "End") {
      e.preventDefault();
      scrollToProgress(keyboardStops[keyboardStops.length - 1] ?? 0.96, false);
    }
  });

  if (brandBtn) brandBtn.addEventListener("click", () => scrollToProgress(0, false));
  if (backToStartBtn) backToStartBtn.addEventListener("click", () => scrollToProgress(0, false));

  railDots.forEach((dot) => {
    dot.addEventListener("click", () => {
      const pVal = parseFloat(dot.getAttribute("data-target-p"));
      if (Number.isFinite(pVal)) scrollToProgress(pVal, false);
    });
  });

  document.querySelectorAll("[data-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dlg = document.getElementById(btn.getAttribute("data-dialog"));
      if (dlg && typeof dlg.showModal === "function") dlg.showModal();
    });
  });

  document.querySelectorAll("[data-jump-p]").forEach((item) => {
    item.addEventListener("click", () => {
      const dlg = item.closest("dialog");
      const pVal = parseFloat(item.getAttribute("data-jump-p"));
      if (dlg) dlg.close();
      if (Number.isFinite(pVal)) scrollToProgress(pVal, false);
    });
  });

  document.querySelectorAll("dialog.story-dialog").forEach((dlg) => {
    dlg.querySelectorAll("[data-close-dialog]").forEach((closeBtn) => {
      closeBtn.addEventListener("click", () => dlg.close());
    });
    dlg.addEventListener("click", (e) => {
      if (e.target === dlg) dlg.close();
    });
  });

  function waitForImage(img, timeoutMs = 12000) {
    if (!img) return Promise.resolve();
    if (img.complete && img.naturalWidth > 0) return Promise.resolve();
    return new Promise((resolve) => {
      let done = false;
      const finish = () => {
        if (done) return;
        done = true;
        img.removeEventListener("load", finish);
        img.removeEventListener("error", finish);
        resolve();
      };
      img.addEventListener("load", finish, { once: true });
      img.addEventListener("error", finish, { once: true });
      window.setTimeout(finish, timeoutMs);
    });
  }

  function collectInitialImgs() {
    if (!screenshotMode) {
      return Array.from(document.querySelectorAll("#scene-1 img"));
    }
    const visible = [];
    document.querySelectorAll(".scene.is-active img, .wipe-layer.is-active img").forEach((img) => {
      if (img.style.visibility !== "hidden") visible.push(img);
    });
    return visible.length > 0 ? visible : Array.from(document.querySelectorAll("#scene-1 img"));
  }

  function warmDecodeOffscreen() {
    const allImgs = Array.from(document.querySelectorAll(".stage-frame img"));
    const queue = allImgs.slice(3);
    const step = () => {
      if (queue.length === 0) return;
      const img = queue.shift();
      if (img && typeof img.decode === "function") {
        img.decode().catch(() => {}).finally(() => {
          if ("requestIdleCallback" in window) {
            window.requestIdleCallback(step, { timeout: 500 });
          } else {
            window.setTimeout(step, 50);
          }
        });
      }
    };
    window.setTimeout(step, 150);
  }

  async function boot() {
    if (screenshotMode && loaderEl) {
      loaderEl.style.display = "none";
    }

    if (pParam !== null) {
      const pVal = clamp(parseFloat(pParam) || 0, 0, 1);
      targetP = pVal;
      currentP = pVal;
      const maxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      window.scrollTo(0, Math.round(pVal * maxScroll));
    }

    render(currentP);

    const initialImgs = collectInitialImgs();
    await Promise.all(initialImgs.map((img) => waitForImage(img)));
    await document.fonts.ready;

    if (!screenshotMode && loaderEl) {
      loaderEl.classList.add("is-hidden");
      warmDecodeOffscreen();
    }

    render(currentP);
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(() => {
        document.body.id = "screenshot-ready";
      });
    });
  }

  boot();
})();
