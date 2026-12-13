import os, re, subprocess, time

old_model_hash = subprocess.check_output(
    ["git", "rev-parse", "e92d085:shogi_model.onnx"], text=True
).strip()

commits = subprocess.check_output(
    ["git", "log", "--format=%H", "-n", "40"], text=True
).splitlines()

trained_sha = None
for sha in commits:
    try:
        h = subprocess.check_output(
            ["git", "rev-parse", f"{sha}:shogi_model.onnx"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        if h != old_model_hash:
            trained_sha = sha
            break
    except subprocess.CalledProcessError:
        continue

if not trained_sha:
    print("❌ 学習済みモデルが履歴から見つかりませんでした")
    raise SystemExit(1)

subprocess.run(["git", "checkout", trained_sha, "--", "shogi_model.onnx"], check=True)
has_classes = (
    subprocess.run(
        ["git", "checkout", trained_sha, "--", "classes.json"],
        stderr=subprocess.DEVNULL,
    ).returncode == 0
)
model_mb = os.path.getsize("shogi_model.onnx") / (1024 * 1024)
print(f"✅ 学習済みAIモデルを復元しました ({trained_sha[:7]}, {model_mb:.1f}MB, classes.json={has_classes})")

target_html_sha = None
for sha in commits:
    if sha.startswith("e92d085"):
        continue
    try:
        txt = subprocess.check_output(["git", "show", f"{sha}:index.html"], text=True, errors="ignore")
    except subprocess.CalledProcessError:
        continue
    if "webgl" in txt and "袖輪郭" not in txt:
        target_html_sha = sha
        break

if not target_html_sha:
    for sha in reversed(commits):
        try:
            txt = subprocess.check_output(["git", "show", f"{sha}:index.html"], text=True, errors="ignore")
            if "webgl" in txt:
                target_html_sha = sha
                break
        except subprocess.CalledProcessError:
            continue

if not target_html_sha:
    print("❌ GPU+差分推論版の index.html が見つかりませんでした")
    raise SystemExit(1)

base_html = subprocess.check_output(["git", "show", f"{target_html_sha}:index.html"], text=True)
base_html = re.sub(r"袖輪郭", "袖輪郭(無効)", base_html)
print(f"✅ スクショ時点の高速AIコード (GPU + 差分推論) を復元しました ({target_html_sha[:7]})")

qr_html = subprocess.check_output(["git", "show", "064ca94:index.html"], text=True)
head_m = re.search(r"<!-- CLOCK_QR_HEAD_START -->[\s\S]*?<!-- CLOCK_QR_HEAD_END -->", qr_html)
ui_m = re.search(r"<!-- CLOCK_QR_UI_START -->[\s\S]*?<!-- CLOCK_QR_UI_END -->", qr_html)
scr_m = re.search(r"<!-- CLOCK_QR_SCRIPT_START -->[\s\S]*?(?:<!-- CLOCK_QR_SCRIPT_END -->|</script>)", qr_html)
if not scr_m:
    for m in re.finditer(r"<script\b[^>]*>[\s\S]*?</script>", qr_html):
        if "_clockConnected" in m.group(0) or "clockQrOpenBtn" in m.group(0):
            scr_m = m
            break

if head_m and ui_m and scr_m and "CLOCK_QR_UI_START" not in base_html:
    head_block = head_m.group(0)
    ui_block = ui_m.group(0)
    scr_block = scr_m.group(0)

    fn_m = re.search(
        r"(async\s+function\s+([A-Za-z0-9_]+)\s*\([^)]*\)\s*\{[\s\S]*?predictBoardProbs\s*\(\s*warpedRgba\s*\)[\s\S]*?\n\s*\})",
        base_html,
    )
    frame_fn_name = fn_m.group(2) if fn_m else ""
    raf_line = ""
    if fn_m:
        after_pred = fn_m.group(0).split("predictBoardProbs", 1)[1]
        raf_m = re.search(r"(requestAnimationFrame\s*\([^)]+\)\s*;)", after_pred)
        if raf_m:
            raf_line = raf_m.group(1)

    bridge_js = ""
    trig_fn_m = re.search(r"window\._isClockTriggeredCall\s*=\s*true\s*;[\s\S]{0,160}?\b([A-Za-z0-9_]+)\s*\(", scr_block)
    if trig_fn_m and frame_fn_name:
        called_fn = trig_fn_m.group(1)
        if called_fn != frame_fn_name and not re.search(rf"\bfunction\s+{re.escape(called_fn)}\b", base_html):
            bridge_js = f"\nwindow.{called_fn} = {frame_fn_name};\n"

    select_prev_frame_js = """
      if (window._clockFrameBuffer && window._clockFrameBuffer.length > 0) {
        const targetTs = performance.now() - 250;
        let best = window._clockFrameBuffer[0];
        let bestDiff = Math.abs(best.ts - targetTs);
        for (let i = 1; i < window._clockFrameBuffer.length; i++) {
          const d = Math.abs(window._clockFrameBuffer[i].ts - targetTs);
          if (d <= bestDiff) { best = window._clockFrameBuffer[i]; bestDiff = d; }
        }
        window._clockOverrideRgba = new Uint8ClampedArray(best.rgba);
      }
"""
    scr_block_patched = re.sub(
        r"(window\._isClockTriggeredCall\s*=\s*true\s*;)",
        select_prev_frame_js + r"\n      \1",
        scr_block,
        count=1,
    )
    if bridge_js:
        scr_block_patched = scr_block_patched.replace("</script>", bridge_js + "</script>", 1)

    hook_code = f"""
        if (!window._clockFrameBuffer) window._clockFrameBuffer = [];
        if (window._clockConnected) {{
          if (window._isClockTriggeredCall) {{
            if (window._clockOverrideRgba) {{
              warpedRgba = window._clockOverrideRgba;
              window._clockOverrideRgba = null;
            }} else if (window._clockFrameBuffer.length > 0) {{
              const targetTs = performance.now() - 250;
              let best = window._clockFrameBuffer[0];
              let bestDiff = Math.abs(best.ts - targetTs);
              for (let i = 1; i < window._clockFrameBuffer.length; i++) {{
                const d = Math.abs(window._clockFrameBuffer[i].ts - targetTs);
                if (d <= bestDiff) {{ best = window._clockFrameBuffer[i]; bestDiff = d; }}
              }}
              warpedRgba = new Uint8ClampedArray(best.rgba);
            }}
          }} else if (!window._isManual) {{
            const nowTs = performance.now();
            window._clockFrameBuffer.push({{ ts: nowTs, rgba: new Uint8ClampedArray(warpedRgba) }});
            while (window._clockFrameBuffer.length > 0 && nowTs - window._clockFrameBuffer[0].ts > 1500) {{
              window._clockFrameBuffer.shift();
            }}
            {raf_line}
            return;
          }}
        }}
"""
    warp_pat = re.compile(r"((?:(?:const|let)\s+)?warpedRgba\s*=\s*[^;\n]+;)")
    if warp_pat.search(base_html):
        base_html = warp_pat.sub(
            lambda m: m.group(1).replace("const ", "let ") + "\n" + hook_code,
            base_html,
            count=1,
        )
        base_html = base_html.replace("</head>", head_block + "\n</head>", 1)
        base_html = base_html.replace("</body>", ui_block + "\n" + scr_block_patched + "\n</body>", 1)
        print("✅ QR時計連携モード（時計押下0.25秒前解析）も統合しました")

ver = int(time.time())
base_html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", base_html)
base_html = re.sub(r"classes\.json(?:\?v=\d+)?", f"classes.json?v={ver}", base_html)

with open("index.html", "w", encoding="utf-8") as f:
    f.write(base_html)

with open("sw.js", "w", encoding="utf-8") as f:
    f.write(f"""// cache-bust-{ver}
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => {{
  e.waitUntil(
    caches.keys().then((ks) => Promise.all(ks.map((k) => caches.delete(k))))
      .then(() => self.registration.unregister())
  );
}});
""")
