(() => {
  const params = new URLSearchParams(window.location.search);
  const screenshotMode = params.get("screenshot") === "1";
  const reducedMotionParam = params.get("reducedMotion") === "1";
  const pParam = params.get("p");

  if (screenshotMode) {
    document.body.classList.add("is-screenshot");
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
  const washDark = document.getElementById("wash-dark");
  const washSky = document.getElementById("wash-sky");

  const sceneEls = [
    document.getElementById("scene-1"),
    document.getElementById("scene-2"),
    document.getElementById("scene-3"),
    document.getElementById("scene-4"),
    document.getElementById("scene-5"),
  ];

  const layers = {
    s1Scene: document.getElementById("s1-scene"),
    s1Mid: document.getElementById("s1-mid"),
    s1Near: document.getElementById("s1-near"),
    coverWrap: document.getElementById("cover-title-wrap"),
    s2Scene: document.getElementById("s2-scene"),
    s2Mid: document.getElementById("s2-mid"),
    s2Near: document.getElementById("s2-near"),
    s3Scene: document.getElementById("s3-scene"),
    s3Near: document.getElementById("s3-near"),
    s4Scene: document.getElementById("s4-scene"),
    s4Mid: document.getElementById("s4-mid"),
    s4Near: document.getElementById("s4-near"),
    s5Scene: document.getElementById("s5-scene"),
    s5Mid: document.getElementById("s5-mid"),
    s5Near: document.getElementById("s5-near"),
  };

  const wipes = {
    w1: document.getElementById("wipe-1"),
    w2L: document.getElementById("wipe-2-left"),
    w2R: document.getElementById("wipe-2-right"),
    w3: document.getElementById("wipe-3"),
    w4: document.getElementById("wipe-4"),
  };

  const copies = [
    document.getElementById("copy-1"),
    document.getElementById("copy-2"),
    document.getElementById("copy-3"),
    document.getElementById("copy-4"),
    document.getElementById("copy-5"),
  ];

  const KEYBOARD_STOPS = [0.0, 0.08, 0.27, 0.52, 0.73, 0.96];

  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const lerp = (a, b, t) => a + (b - a) * t;
  const invLerp = (a, b, v) => clamp((v - a) / (b - a), 0, 1);
  const smoothstep = (t) => {
    const c = clamp(t, 0, 1);
    return c * c * (3 - 2 * c);
  };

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

  function computeWindowOpacity(p, fadeInStart, fadeInEnd, fadeOutStart, fadeOutEnd) {
    if (p < fadeInStart || p > fadeOutEnd) return 0;
    if (p < fadeInEnd) return smoothstep(invLerp(fadeInStart, fadeInEnd, p));
    if (p > fadeOutStart) return 1 - smoothstep(invLerp(fadeOutStart, fadeOutEnd, p));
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
    const activeIdx = p < 0.18 ? 0 : p < 0.41 ? 1 : p < 0.63 ? 2 : p < 0.84 ? 3 : 4;
    railDots.forEach((dot, idx) => {
      const isCurr = idx === activeIdx;
      dot.classList.toggle("is-active", isCurr);
      if (isCurr) dot.setAttribute("aria-current", "step");
      else dot.removeAttribute("aria-current");
    });
  }

  function render(p) {
    const rm = isReducedMotion();
    const px = allowPointerParallax() ? pointerX : 0;
    const py = allowPointerParallax() ? pointerY : 0;

    // Corner header & progress rail hidden cleanly at p = 0, revealed once scrolling starts
    const headerVisible = p >= 0.035;
    headerEl.classList.toggle("is-visible", headerVisible);
    if (headerVisible) {
      headerEl.removeAttribute("inert");
    } else {
      headerEl.setAttribute("inert", "");
    }
    const lightNav = p >= 0.41;
    headerEl.classList.toggle("is-light-nav", lightNav);
    brandBtn.classList.toggle("is-light", lightNav);
    updateRail(p, headerVisible);

    // =========================================================================
    // SCENE 1 (0.000 .. 0.210; main beat 0.000 .. 0.150, outgoing T1->2 0.150 .. 0.210)
    // =========================================================================
    const s1Active = p < 0.210;
    setVisible(sceneEls[0], s1Active);
    if (s1Active) {
      const t1 = invLerp(0.0, 0.210, p);
      const s1SceneScale = rm ? 1.02 : lerp(1.01, 1.06, t1);
      const s1SceneTx = rm ? 0 : lerp(0.5, -1.2, t1) + px * -0.45;
      const s1SceneTy = rm ? 0 : py * -0.35;
      setLayerTransform(layers.s1Scene, s1SceneTx, s1SceneTy, s1SceneScale, true);

      const coverOp = p <= 0.02 ? 1 : 1 - smoothstep(invLerp(0.02, 0.068, p));
      if (coverOp > 0.01) {
        layers.coverWrap.style.visibility = "visible";
        layers.coverWrap.style.opacity = coverOp.toFixed(3);
        const titleTy = rm ? 0 : lerp(0, -4.5, invLerp(0, 0.068, p)) + py * 0.45;
        const titleTx = rm ? 0 : px * 0.55;
        layers.coverWrap.style.transform = `translate3d(${titleTx.toFixed(3)}%, ${titleTy.toFixed(3)}%, 0)`;
        layers.coverWrap.setAttribute("aria-hidden", "false");
      } else {
        layers.coverWrap.style.visibility = "hidden";
        layers.coverWrap.style.opacity = "0";
        layers.coverWrap.setAttribute("aria-hidden", "true");
      }

      const midTx = rm ? 0 : lerp(0.0, 5.5, t1) + Math.max(0, px * 0.7);
      const midTy = rm ? 0 : lerp(0.0, 3.8, t1) + Math.max(0, py * 0.5);
      setLayerTransform(layers.s1Mid, midTx, midTy, rm ? 1.0 : lerp(1.0, 1.06, t1), true);

      const nearVisible = p < 0.149;
      if (nearVisible) {
        const tn1 = invLerp(0.0, 0.149, p);
        const nearScale = rm ? 1.03 : lerp(1.02, 1.24, smoothstep(tn1));
        setLayerTransform(layers.s1Near, px * 0.9, py * 0.7, nearScale, true);
      } else {
        setLayerTransform(layers.s1Near, 0, 0, 1, false);
      }

      const c1Op = computeWindowOpacity(p, 0.055, 0.075, 0.132, 0.150);
      setCopyState(copies[0], c1Op, rm ? 0 : (1 - c1Op) * 10);
    } else {
      setLayerTransform(layers.s1Scene, 0, 0, 1, false);
      setLayerTransform(layers.s1Mid, 0, 0, 1, false);
      setLayerTransform(layers.s1Near, 0, 0, 1, false);
      setCopyState(copies[0], 0);
    }

    // =========================================================================
    // TRANSITION 1 -> 2 (0.150 .. 0.210, wipe-1 lateral R->L)
    // =========================================================================
    const inT12 = p >= 0.150 && p <= 0.210;
    setVisible(wipes.w1, inT12);
    let s2Clip = "none";
    if (inT12) {
      const tw = invLerp(0.150, 0.210, p);
      const txPct = lerp(67.5, -67.5, tw);
      wipes.w1.style.willChange = "transform";
      wipes.w1.style.transform = `translate3d(${txPct.toFixed(3)}%, 0, 0)`;
      const seamPct = clamp(49.85 + txPct, 0, 100);
      s2Clip = `inset(0 0 0 ${seamPct.toFixed(3)}%)`;
    }

    // =========================================================================
    // SCENE 2 (0.150 .. 0.410)
    // =========================================================================
    const s2Active = p >= 0.150 && p < 0.410;
    setVisible(sceneEls[1], s2Active);
    if (s2Active) {
      sceneEls[1].style.clipPath = s2Clip;
      const t2 = invLerp(0.150, 0.410, p);
      setLayerTransform(
        layers.s2Scene,
        (rm ? 0 : lerp(-1.0, 1.0, t2)) + px * -0.45,
        py * -0.35,
        rm ? 1.02 : lerp(1.01, 1.055, t2),
        true
      );
      setLayerTransform(
        layers.s2Mid,
        (rm ? 0 : lerp(0.0, 5.2, t2)) + Math.max(0, px * 0.7),
        (rm ? 0 : lerp(0.0, 3.2, t2)) + Math.max(0, py * 0.5),
        rm ? 1.0 : lerp(1.0, 1.05, t2),
        true
      );
      setLayerTransform(
        layers.s2Near,
        px * 0.85,
        py * 0.65,
        rm ? 1.03 : lerp(1.02, 1.15, t2),
        true
      );
      const c2Op = computeWindowOpacity(p, 0.215, 0.240, 0.355, 0.380);
      setCopyState(copies[1], c2Op, rm ? 0 : (1 - c2Op) * 10);
    } else {
      setLayerTransform(layers.s2Scene, 0, 0, 1, false);
      setLayerTransform(layers.s2Mid, 0, 0, 1, false);
      setLayerTransform(layers.s2Near, 0, 0, 1, false);
      setCopyState(copies[1], 0);
    }

    // =========================================================================
    // TRANSITION 2 -> 3 (0.380 .. 0.440, symmetrical parting foliage curtains)
    // =========================================================================
    const inT23 = p >= 0.380 && p <= 0.440;
    setVisible(wipes.w2L, inT23);
    setVisible(wipes.w2R, inT23);
    if (inT23) {
      const tw = invLerp(0.380, 0.440, p);
      let leftTx, rightTx, scaleX;
      if (tw <= 0.5) {
        const u = smoothstep(tw / 0.5);
        leftTx = lerp(-36, 0, u);
        rightTx = lerp(36, 0, u);
        scaleX = lerp(1.0, 2.22, u);
      } else {
        const u = smoothstep((tw - 0.5) / 0.5);
        leftTx = lerp(0, -36, u);
        rightTx = lerp(0, 36, u);
        scaleX = lerp(2.22, 1.0, u);
      }
      wipes.w2L.style.willChange = "transform";
      wipes.w2R.style.willChange = "transform";
      wipes.w2L.style.transform = `translate3d(${leftTx.toFixed(3)}%, 0, 0) scaleX(${scaleX.toFixed(4)})`;
      wipes.w2R.style.transform = `translate3d(${rightTx.toFixed(3)}%, 0, 0) scaleX(${scaleX.toFixed(4)})`;
    }

    // =========================================================================
    // SCENE 3 (0.410 .. 0.660)
    // =========================================================================
    let c3Op = 0;
    const s3Active = p >= 0.410 && p <= 0.660;
    setVisible(sceneEls[2], s3Active);
    if (s3Active) {
      const t3 = invLerp(0.410, 0.660, p);
      setLayerTransform(
        layers.s3Scene,
        (rm ? 0 : lerp(0.8, -0.8, t3)) + px * -0.45,
        (rm ? 0 : lerp(0.6, -0.6, t3)) + py * -0.35,
        rm ? 1.02 : lerp(1.01, 1.055, t3),
        true
      );
      setLayerTransform(
        layers.s3Near,
        (rm ? 0 : lerp(0.0, 5.5, t3)) + Math.max(0, px * 0.9),
        (rm ? 0 : lerp(0.0, -3.8, t3)) + Math.min(0, py * 0.7),
        rm ? 1.02 : lerp(1.01, 1.12, t3),
        true
      );
      if (!rm && p < 0.49) {
        const blurPx = lerp(3.2, 0, smoothstep(invLerp(0.410, 0.485, p)));
        layers.s3Near.style.filter = blurPx >= 0.15 ? `blur(${blurPx.toFixed(2)}px)` : "none";
      } else {
        layers.s3Near.style.filter = "none";
      }

      c3Op = computeWindowOpacity(p, 0.450, 0.475, 0.575, 0.600);
      setCopyState(copies[2], c3Op, rm ? 0 : (1 - c3Op) * 10);
    } else {
      setLayerTransform(layers.s3Scene, 0, 0, 1, false);
      setLayerTransform(layers.s3Near, 0, 0, 1, false);
      setCopyState(copies[2], 0);
    }

    // =========================================================================
    // TRANSITION 3 -> 4 (0.600 .. 0.660, wipe-3 vertical B->T)
    // =========================================================================
    const inT34 = p >= 0.600 && p <= 0.660;
    setVisible(wipes.w3, inT34);
    let s4Clip = "none";
    if (inT34) {
      const tw = invLerp(0.600, 0.660, p);
      const tyPct = lerp(70.0, -70.0, tw);
      wipes.w3.style.willChange = "transform";
      wipes.w3.style.transform = `translate3d(0, ${tyPct.toFixed(3)}%, 0)`;
      const seamY = clamp(50.11 + tyPct, 0, 100);
      s4Clip = `inset(${seamY.toFixed(3)}% 0 0 0)`;
    }

    // =========================================================================
    // SCENE 4 (0.600 .. 0.870)
    // =========================================================================
    let c4Op = 0;
    const s4Active = p >= 0.600 && p <= 0.870;
    setVisible(sceneEls[3], s4Active);
    if (s4Active) {
      sceneEls[3].style.clipPath = s4Clip;
      const t4 = invLerp(0.600, 0.870, p);
      setLayerTransform(
        layers.s4Scene,
        (rm ? 0 : lerp(-0.9, 0.9, t4)) + px * -0.45,
        (rm ? 0 : lerp(0.4, -0.5, t4)) + py * -0.35,
        rm ? 1.02 : lerp(1.01, 1.055, t4),
        true
      );
      setLayerTransform(
        layers.s4Mid,
        (rm ? 0 : lerp(0.0, 5.2, t4)) + Math.max(0, px * 0.7),
        (rm ? 0 : lerp(0.0, 3.4, t4)) + Math.max(0, py * 0.5),
        rm ? 1.0 : lerp(1.0, 1.06, t4),
        true
      );
      const s4NearVisible = p < 0.809;
      if (s4NearVisible) {
        const tn4 = invLerp(0.600, 0.809, p);
        setLayerTransform(
          layers.s4Near,
          (rm ? 0 : lerp(0.0, 7.5, tn4)) + Math.max(0, px * 0.9),
          (rm ? 0 : lerp(0.0, -5.0, tn4)) + Math.min(0, py * 0.7),
          rm ? 1.01 : lerp(1.0, 1.12, tn4),
          true
        );
      } else {
        setLayerTransform(layers.s4Near, 0, 0, 1, false);
      }

      c4Op = computeWindowOpacity(p, 0.665, 0.690, 0.785, 0.810);
      setCopyState(copies[3], c4Op, rm ? 0 : (1 - c4Op) * 10);
    } else {
      setLayerTransform(layers.s4Scene, 0, 0, 1, false);
      setLayerTransform(layers.s4Mid, 0, 0, 1, false);
      setLayerTransform(layers.s4Near, 0, 0, 1, false);
      setCopyState(copies[3], 0);
    }

    // =========================================================================
    // TRANSITION 4 -> 5 (0.810 .. 0.870, wipe-4 lateral R->L)
    // =========================================================================
    const inT45 = p >= 0.810 && p <= 0.870;
    setVisible(wipes.w4, inT45);
    let s5Clip = "none";
    if (inT45) {
      const tw = invLerp(0.810, 0.870, p);
      const txPct = lerp(68.0, -68.0, tw);
      wipes.w4.style.willChange = "transform";
      wipes.w4.style.transform = `translate3d(${txPct.toFixed(3)}%, 0, 0)`;
      const seamPct = clamp(50.0 + txPct, 0, 100);
      s5Clip = `inset(0 0 0 ${seamPct.toFixed(3)}%)`;
    }

    // =========================================================================
    // SCENE 5 FINALE (0.810 .. 1.000)
    // =========================================================================
    let c5Op = 0;
    const s5Active = p >= 0.810;
    setVisible(sceneEls[4], s5Active);
    if (s5Active) {
      sceneEls[4].style.clipPath = s5Clip;
      const t5 = invLerp(0.810, 1.000, p);
      setLayerTransform(
        layers.s5Scene,
        (rm ? 0 : lerp(0.8, -0.8, t5)) + px * -0.45,
        py * -0.35,
        rm ? 1.02 : lerp(1.01, 1.05, t5),
        true
      );
      setLayerTransform(
        layers.s5Mid,
        (rm ? 0 : lerp(0.0, 4.2, t5)) + Math.max(0, px * 0.7),
        (rm ? 0 : lerp(0.0, 2.5, t5)) + Math.max(0, py * 0.5),
        rm ? 1.0 : lerp(1.0, 1.05, t5),
        true
      );
      setLayerTransform(
        layers.s5Near,
        (rm ? 0 : lerp(0.0, 4.8, t5)) + Math.max(0, px * 0.9),
        (rm ? 0 : lerp(0.0, -2.8, t5)) + Math.min(0, py * 0.7),
        rm ? 1.01 : lerp(1.0, 1.09, t5),
        true
      );

      c5Op = p >= 0.870 ? smoothstep(invLerp(0.870, 0.900, p)) : 0;
      setCopyState(copies[4], c5Op, rm ? 0 : (1 - c5Op) * 10);
    } else {
      setLayerTransform(layers.s5Scene, 0, 0, 1, false);
      setLayerTransform(layers.s5Mid, 0, 0, 1, false);
      setLayerTransform(layers.s5Near, 0, 0, 1, false);
      setCopyState(copies[4], 0);
    }

    // Update seamless viewport-corner atmospheric washes
    if (washDark) washDark.style.opacity = Math.max(c3Op, c4Op).toFixed(3);
    if (washSky) washSky.style.opacity = c5Op.toFixed(3);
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

  // Keyboard chapter stepping (ArrowUp/ArrowDown/PageUp/PageDown/Home/End)
  window.addEventListener("keydown", (e) => {
    if (document.querySelector("dialog[open]")) return;
    const tag = e.target && e.target.tagName ? e.target.tagName.toLowerCase() : "";
    if (tag === "input" || tag === "textarea" || tag === "select") return;

    const p = getScrollProgress();
    if (e.key === "ArrowDown" || e.key === "PageDown") {
      const next = KEYBOARD_STOPS.find((s) => s > p + 0.025);
      if (next !== undefined) {
        e.preventDefault();
        scrollToProgress(next, false);
      }
    } else if (e.key === "ArrowUp" || e.key === "PageUp") {
      const prev = [...KEYBOARD_STOPS].reverse().find((s) => s < p - 0.025);
      if (prev !== undefined) {
        e.preventDefault();
        scrollToProgress(prev, false);
      }
    } else if (e.key === "Home") {
      e.preventDefault();
      scrollToProgress(0, false);
    } else if (e.key === "End") {
      e.preventDefault();
      scrollToProgress(0.96, false);
    }
  });

  brandBtn.addEventListener("click", () => scrollToProgress(0, false));
  backToStartBtn.addEventListener("click", () => scrollToProgress(0, false));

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
      return [layers.s1Scene, layers.s1Mid, layers.s1Near];
    }
    const visible = [];
    document.querySelectorAll(".scene.is-active img, .wipe-layer.is-active img").forEach((img) => {
      if (img.style.visibility !== "hidden") visible.push(img);
    });
    return visible.length > 0 ? visible : [layers.s1Scene, layers.s1Mid, layers.s1Near];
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
    if (screenshotMode) {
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

    if (!screenshotMode) {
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
