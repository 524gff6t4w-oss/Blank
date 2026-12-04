(function(){
  const isMobile = /iPhone|iPad|iPod|Android/i.test(navigator.userAgent) || window.innerWidth <= 900;

  // 1. タップ反応の高速化と重いブラー描画のカット
  const st = document.createElement("style");
  st.id = "mobileBoostStyle";
  st.textContent =
    "button, input, select, textarea, a { touch-action: manipulation; }\n" +
    "@media (max-width: 900px) {\n" +
    "  * { backdrop-filter: none !important; -webkit-backdrop-filter: none !important; }\n" +
    "}\n";
  (document.head || document.documentElement).appendChild(st);

  // 2. 画像データの読み取り計算を高速化（GPU→CPU転送の待ち時間をカット）
  if (window.HTMLCanvasElement) {
    const origGetContext = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function(type, attrs) {
      if (type === "2d") {
        const opt = Object.assign({}, attrs || {}, { willReadFrequently: true });
        return origGetContext.call(this, type, opt);
      }
      return origGetContext.call(this, type, attrs);
    };
  }

  // 3. スマホカメラの解像度を軽量サイズ（640x480）にして1回あたりの計算量を削減
  if (isMobile && navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
    const origGUM = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = function(constraints) {
      if (constraints && constraints.video) {
        const cloned = Object.assign({}, constraints);
        const v = constraints.video === true ? {} : Object.assign({}, constraints.video);
        v.width = { ideal: 640, max: 800 };
        v.height = { ideal: 480, max: 600 };
        v.frameRate = { ideal: 20, max: 30 };
        cloned.video = v;
        return origGUM(cloned).catch(function() {
          return origGUM(constraints);
        });
      }
      return origGUM(constraints);
    };
  }

  // 4. 対局中の画面消灯・スリープ防止（Wake Lock）
  let wakeLock = null;
  let badge = null;

  function updateBadge(active) {
    if (!badge) return;
    badge.textContent = active ? "🔆 画面消灯防止ON" : "🌙 画面タップで消灯防止";
    badge.style.color = active ? "#34d399" : "#fbbf24";
    badge.style.borderColor = active ? "#065f46" : "#78350f";
  }

  async function requestWakeLock() {
    if (!("wakeLock" in navigator)) return;
    if (wakeLock && !wakeLock.released) {
      updateBadge(true);
      return;
    }
    try {
      wakeLock = await navigator.wakeLock.request("screen");
      updateBadge(true);
      wakeLock.addEventListener("release", function() {
        wakeLock = null;
        updateBadge(false);
      });
    } catch (e) {
      updateBadge(false);
    }
  }

  function initBadge() {
    if (badge || !document.body) return;
    badge = document.createElement("div");
    badge.id = "wakeLockStatusBadge";
    badge.style.cssText =
      "position:fixed;bottom:8px;right:8px;z-index:9500;padding:4px 9px;border-radius:999px;" +
      "background:rgba(15,23,42,0.88);border:1px solid #334155;font-size:0.72rem;font-weight:bold;" +
      "color:#94a3b8;pointer-events:auto;cursor:pointer;box-shadow:0 2px 6px rgba(0,0,0,0.4);";
    badge.textContent = "🔆 消灯防止待機中";
    badge.onclick = requestWakeLock;
    document.body.appendChild(badge);
    requestWakeLock();
  }

  ["pointerdown", "touchstart", "click"].forEach(function(ev) {
    document.addEventListener(ev, requestWakeLock, { passive: true });
  });
  document.addEventListener("visibilitychange", function() {
    if (document.visibilityState === "visible") requestWakeLock();
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initBadge);
  } else {
    initBadge();
  }
})();
