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
    wasActive: null,
    lastClip: null,
    copyEl: s.copy && s.copy.id ? document.getElementById(s.copy.id) : null,
    copyState: { wasVisible: null, lastOp: "", lastY: "" },
    layers: (s.layers || []).map((l) => ({
      cfg: l,
      el: document.getElementById(l.id),
      wasVisible: null,
      lastBlur: null,
    })),
  }));

  const wipeRefs = wipesCfg.map((w) => ({
    cfg: w,
    el: w.id ? document.getElementById(w.id) : null,
    leftEl: w.leftId ? document.getElementById(w.leftId) : null,
    rightEl: w.rightId ? document.getElementById(w.rightId) : null,
    wasActive: null,
    wasLeftActive: null,
    wasRightActive: null,
  }));

  let cachedMaxScroll = 1;
  let targetP = pParam !== null ? clamp(parseFloat(pParam) || 0, 0, 1) : 0;
  let currentP = targetP;
  let pointerX = 0;
  let pointerY = 0;
  let targetPointerX = 0;
  let targetPointerY = 0;
  let rafId = 0;
  let lastFrameTime = 0;
  let isTouchInput = mqlCoarse.matches;
  let isScrolling = false;
  let scrollIdleTimer = 0;

  let hasRendered = false;
  let lastRenderedP = -1;
  let lastRenderedPx = 0;
  let lastRenderedPy = 0;

  let prevHeaderVisible = null;
  let prevLightNav = null;
  let prevActiveRailIdx = -1;
  let prevCoverVisible = null;
  let prevDarkWash = "";
  let prevSkyWash = "";

  function updateScrollMetrics() {
    cachedMaxScroll = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
  }

  function setSceneVisible(ref, active) {
    const el = ref.el;
    if (!el || ref.wasActive === active) return;
    ref.wasActive = active;
    if (active) {
      el.classList.add("is-active");
    } else {
      el.classList.remove("is-active");
      if (ref.lastClip !== "none") {
        el.style.clipPath = "none";
        ref.lastClip = "none";
      }
    }
  }

  function setWipeVisible(el, prevFlag, active) {
    if (!el || prevFlag === active) return active;
    if (active) {
      el.classList.add("is-active");
      el.style.willChange = "transform";
    } else {
      el.classList.remove("is-active");
      el.style.willChange = "auto";
    }
    return active;
  }

  function setLayerTransform(lRef, txPct, tyPct, scale = 1, active = true) {
    const el = lRef.el;
    if (!el) return;
    if (!active) {
      if (lRef.wasVisible !== false) {
        lRef.wasVisible = false;
        el.style.visibility = "hidden";
        el.style.willChange = "auto";
        if (lRef.lastBlur !== "none") {
          el.style.filter = "none";
          lRef.lastBlur = "none";
        }
      }
      return;
    }
    if (lRef.wasVisible !== true) {
      lRef.wasVisible = true;
      el.style.visibility = "visible";
      el.style.willChange = "transform";
    }
    el.style.transform = `translate3d(${txPct.toFixed(3)}%, ${tyPct.toFixed(3)}%, 0) scale(${scale.toFixed(4)})`;
  }

  function setCopyState(el, state, opacity, yOffsetPx = 0) {
    if (!el) return;
    const vis = opacity > 0.01;
    const tx = el.classList.contains("beat-copy--top-center") ? "-50%" : "0";
    if (state.wasVisible !== vis) {
      state.wasVisible = vis;
      el.classList.toggle("is-active", vis);
      el.setAttribute("aria-hidden", vis ? "false" : "true");
    }
    const opStr = vis ? opacity.toFixed(3) : "0";
    if (state.lastOp !== opStr) {
      state.lastOp = opStr;
      el.style.opacity = opStr;
    }
    const yStr = vis ? yOffsetPx.toFixed(1) : "14";
    if (state.lastY !== yStr) {
      state.lastY = yStr;
      el.style.transform = `translate3d(${tx}, ${yStr}px, 0)`;
    }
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
    if (prevHeaderVisible !== visible) {
      railEl.classList.toggle("is-visible", visible);
      if (visible) {
        railEl.removeAttribute("inert");
      } else {
        railEl.setAttribute("inert", "");
      }
    }
    let activeIdx = railThresholds.length;
    for (let i = 0; i < railThresholds.length; i++) {
      if (p < railThresholds[i]) {
        activeIdx = i;
        break;
      }
    }
    if (prevActiveRailIdx !== activeIdx) {
      prevActiveRailIdx = activeIdx;
      railDots.forEach((dot, idx) => {
        const isCurr = idx === activeIdx;
        dot.classList.toggle("is-active", isCurr);
        if (isCurr) dot.setAttribute("aria-current", "step");
        else dot.removeAttribute("aria-current");
      });
    }
  }

  function evaluateWipes(p) {
    const sceneClips = {};
    for (const ref of wipeRefs) {
      const w = ref.cfg;
      const active = p >= w.startP && p <= w.endP;
      if (w.type === "wings") {
        ref.wasLeftActive = setWipeVisible(ref.leftEl, ref.wasLeftActive, active);
        ref.wasRightActive = setWipeVisible(ref.rightEl, ref.wasRightActive, active);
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
          ref.leftEl.style.transform = `translate3d(${leftTx.toFixed(3)}%, 0, 0) scaleX(${scaleX.toFixed(4)})`;
          ref.rightEl.style.transform = `translate3d(${rightTx.toFixed(3)}%, 0, 0) scaleX(${scaleX.toFixed(4)})`;
        }
        continue;
      }

      ref.wasActive = setWipeVisible(ref.el, ref.wasActive, active);
      if (active && ref.el) {
        const tw = invLerp(w.startP, w.endP, p);
        if (w.type === "vertical") {
          const [ty0, ty1] = w.ty || [70.0, -70.0];
          const tyPct = lerp(ty0, ty1, tw);
          ref.el.style.transform = `translate3d(0, ${tyPct.toFixed(3)}%, 0)`;
          if (w.targetSceneId) {
            const seamY = clamp((w.seamOffset ?? 50.11) + tyPct, 0, 100);
            sceneClips[w.targetSceneId] = `inset(${seamY.toFixed(3)}% 0 0 0)`;
          }
        } else {
          const [tx0, tx1] = w.tx || [67.5, -67.5];
          const txPct = lerp(tx0, tx1, tw);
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
    const allowPtr = allowPointerParallax();
    const px = allowPtr ? pointerX : 0;
    const py = allowPtr ? pointerY : 0;
    const allowBlur = !rm && !mqlCoarse.matches;

    const headerVisible = p >= headerShowP;
    const lightNav = p >= lightNavP;
    if (headerEl) {
      if (prevHeaderVisible !== headerVisible) {
        headerEl.classList.toggle("is-visible", headerVisible);
        if (headerVisible) headerEl.removeAttribute("inert");
        else headerEl.setAttribute("inert", "");
      }
      if (prevLightNav !== lightNav) {
        prevLightNav = lightNav;
        headerEl.classList.toggle("is-light-nav", lightNav);
        if (brandBtn) brandBtn.classList.toggle("is-light", lightNav);
      }
    }
    updateRail(p, headerVisible);
    prevHeaderVisible = headerVisible;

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

      setSceneVisible(ref, active);

      if (active) {
        const targetClip = sceneClips[sc.id] || "none";
        if (ref.el && ref.lastClip !== targetClip) {
          ref.lastClip = targetClip;
          ref.el.style.clipPath = targetClip;
        }
        const tScene = invLerp(sc.startP, sc.endP, p);

        if (sIdx === 0 && coverWrapEl) {
          const coverOp = p <= coverFadeRange[0]
            ? 1
            : 1 - smoothstep(invLerp(coverFadeRange[0], coverFadeRange[1], p));
          const coverVis = coverOp > 0.01;
          if (coverVis) {
            if (prevCoverVisible !== true) {
              prevCoverVisible = true;
              coverWrapEl.style.visibility = "visible";
              coverWrapEl.setAttribute("aria-hidden", "false");
            }
            coverWrapEl.style.opacity = coverOp.toFixed(3);
            const titleTy = rm ? 0 : lerp(0, -4.5, invLerp(0, coverFadeRange[1], p)) + py * 0.45;
            const titleTx = rm ? 0 : px * 0.55;
            coverWrapEl.style.transform = `translate3d(${titleTx.toFixed(3)}%, ${titleTy.toFixed(3)}%, 0)`;
          } else if (prevCoverVisible !== false) {
            prevCoverVisible = false;
            coverWrapEl.style.visibility = "hidden";
            coverWrapEl.style.opacity = "0";
            coverWrapEl.setAttribute("aria-hidden", "true");
          }
        }

        for (const lRef of ref.layers) {
          const lc = lRef.cfg;
          if (typeof lc.hideAtP === "number" && p >= lc.hideAtP) {
            setLayerTransform(lRef, 0, 0, 1, false);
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

          setLayerTransform(lRef, txVal, tyVal, scVal, true);

          if (lRef.el && lc.blur) {
            const [bStart, bEnd, bPx] = lc.blur;
            let blurStr = "none";
            if (allowBlur && p < bEnd) {
              const blurVal = lerp(bPx, 0, smoothstep(invLerp(bStart, bEnd, p)));
              if (blurVal >= 0.15) blurStr = `blur(${blurVal.toFixed(2)}px)`;
            }
            if (lRef.lastBlur !== blurStr) {
              lRef.lastBlur = blurStr;
              lRef.el.style.filter = blurStr;
            }
          }
        }

        if (ref.copyEl && sc.copy) {
          const cOp = computeWindowOpacity(p, sc.copy);
          setCopyState(ref.copyEl, ref.copyState, cOp, rm ? 0 : (1 - cOp) * 10);
          if (sc.copy.wash === "dark") maxDarkWash = Math.max(maxDarkWash, cOp);
          else if (sc.copy.wash === "sky") maxSkyWash = Math.max(maxSkyWash, cOp);
        }
      } else {
        for (const lRef of ref.layers) {
          setLayerTransform(lRef, 0, 0, 1, false);
        }
        setCopyState(ref.copyEl, ref.copyState, 0);
      }
    }

    const darkStr = maxDarkWash.toFixed(3);
    if (washDark && prevDarkWash !== darkStr) {
      prevDarkWash = darkStr;
      washDark.style.opacity = darkStr;
    }
    const skyStr = maxSkyWash.toFixed(3);
    if (washSky && prevSkyWash !== skyStr) {
      prevSkyWash = skyStr;
      washSky.style.opacity = skyStr;
    }
  }

  function getScrollProgress() {
    return clamp(window.scrollY / cachedMaxScroll, 0, 1);
  }

  function tick(now) {
    rafId = 0;
    const rm = isReducedMotion() || screenshotMode;
    const directScroll = rm || isTouchInput;
    const dt = lastFrameTime ? clamp((now - lastFrameTime) / 1000, 0.004, 0.033) : 1 / 60;
    lastFrameTime = now;

    if (directScroll) {
      currentP = targetP;
      if (rm || !allowPointerParallax()) {
        pointerX = 0;
        pointerY = 0;
      }
    } else {
      const pAlpha = 1 - Math.exp(-10.5 * dt);
      const ptrAlpha = 1 - Math.exp(-7.8 * dt);
      currentP += (targetP - currentP) * pAlpha;
      pointerX += (targetPointerX - pointerX) * ptrAlpha;
      pointerY += (targetPointerY - pointerY) * ptrAlpha;
    }

    if (
      !hasRendered ||
      Math.abs(currentP - lastRenderedP) >= 1e-5 ||
      Math.abs(pointerX - lastRenderedPx) >= 1e-4 ||
      Math.abs(pointerY - lastRenderedPy) >= 1e-4
    ) {
      render(currentP);
      hasRendered = true;
      lastRenderedP = currentP;
      lastRenderedPx = pointerX;
      lastRenderedPy = pointerY;
    }

    const stillMoving =
      !directScroll &&
      (Math.abs(targetP - currentP) > 0.0003 ||
        Math.abs(targetPointerX - pointerX) > 0.002 ||
        Math.abs(targetPointerY - pointerY) > 0.002);
    if (stillMoving) {
      rafId = window.requestAnimationFrame(tick);
    } else {
      lastFrameTime = 0;
    }
  }

  function scheduleRender() {
    if (!rafId) rafId = window.requestAnimationFrame(tick);
  }

  function scrollToProgress(p, instant = false) {
    updateScrollMetrics();
    const y = Math.round(clamp(p, 0, 1) * cachedMaxScroll);
    window.scrollTo({ top: y, behavior: instant || isReducedMotion() ? "auto" : "smooth" });
  }

  window.addEventListener(
    "touchstart",
    () => {
      isTouchInput = true;
    },
    { passive: true }
  );

  window.addEventListener(
    "wheel",
    () => {
      isTouchInput = false;
    },
    { passive: true }
  );

  window.addEventListener(
    "pointerdown",
    (e) => {
      if (e.pointerType === "touch") isTouchInput = true;
      else if (e.pointerType === "mouse") isTouchInput = false;
    },
    { passive: true }
  );

  window.addEventListener(
    "scroll",
    () => {
      isScrolling = true;
      if (scrollIdleTimer) window.clearTimeout(scrollIdleTimer);
      scrollIdleTimer = window.setTimeout(() => {
        isScrolling = false;
      }, 180);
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

  const handleViewportChange = () => {
    updateScrollMetrics();
    targetP = getScrollProgress();
    if (isTouchInput || isReducedMotion()) {
      currentP = targetP;
    }
    render(currentP);
    hasRendered = true;
    lastRenderedP = currentP;
  };

  window.addEventListener("resize", handleViewportChange, { passive: true });
  window.addEventListener("orientationchange", handleViewportChange, { passive: true });
  window.addEventListener("load", updateScrollMetrics, { once: true });

  window.addEventListener("keydown", (e) => {
    if (document.querySelector("dialog[open]")) return;
    const tag = e.target && e.target.tagName ? e.target.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "textarea" || tag === "select") return;

    isTouchInput = false;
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

  function collectOrderedWarmImgs() {
    const ordered = [];
    const seen = new Set();
    const pushImgs = (selector) => {
      document.querySelectorAll(selector).forEach((img) => {
        if (!seen.has(img)) {
          seen.add(img);
          ordered.push(img);
        }
      });
    };

    document.querySelectorAll("#scene-1 img").forEach((img) => seen.add(img));
    pushImgs("#wipe-1 img");
    pushImgs("#scene-2 img");
    pushImgs("#wipe-2-left img, #wipe-2-right img");
    pushImgs("#scene-3 img");
    pushImgs("#wipe-3 img");
    pushImgs("#scene-4 img");
    pushImgs("#wipe-4 img");
    pushImgs("#scene-5 img");
    pushImgs(".stage-frame img");
    return ordered;
  }

  function warmDecodeOffscreen() {
    const queue = collectOrderedWarmImgs();
    const scheduleNext = (delayMs = 50) => {
      if (queue.length === 0) return;
      if ("requestIdleCallback" in window && delayMs <= 60) {
        window.requestIdleCallback(step, { timeout: 500 });
      } else {
        window.setTimeout(step, delayMs);
      }
    };
    const step = () => {
      if (queue.length === 0) return;
      if (isScrolling) {
        window.setTimeout(step, 200);
        return;
      }
      const img = queue.shift();
      if (img && typeof img.decode === "function") {
        img.decode().catch(() => {}).finally(() => scheduleNext(50));
      } else {
        scheduleNext(50);
      }
    };
    window.setTimeout(step, 150);
  }

  async function boot() {
    if (screenshotMode && loaderEl) {
      loaderEl.style.display = "none";
    }

    updateScrollMetrics();

    if (pParam !== null) {
      const pVal = clamp(parseFloat(pParam) || 0, 0, 1);
      targetP = pVal;
      currentP = pVal;
      window.scrollTo(0, Math.round(pVal * cachedMaxScroll));
    }

    render(currentP);
    hasRendered = true;
    lastRenderedP = currentP;

    const initialImgs = collectInitialImgs();
    await Promise.all(initialImgs.map((img) => waitForImage(img)));
    await document.fonts.ready;

    if (!screenshotMode && loaderEl) {
      loaderEl.classList.add("is-hidden");
      warmDecodeOffscreen();
    }

    updateScrollMetrics();
    render(currentP);
    lastRenderedP = currentP;
    window.requestAnimationFrame(() => {
      window.requestAnimationFrame(() => {
        document.body.id = "screenshot-ready";
      });
    });
  }

  boot();
})();
