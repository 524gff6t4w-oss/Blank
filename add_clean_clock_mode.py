import re, subprocess, time

base_html = subprocess.check_output(["git", "show", "e92d085:index.html"], text=True)
qr_html = subprocess.check_output(["git", "show", "064ca94:index.html"], text=True)

head_m = re.search(r"<!-- CLOCK_QR_HEAD_START -->[\s\S]*?<!-- CLOCK_QR_HEAD_END -->", qr_html)
ui_m = re.search(r"<!-- CLOCK_QR_UI_START -->[\s\S]*?<!-- CLOCK_QR_UI_END -->", qr_html)
scr_m = re.search(r"<!-- CLOCK_QR_SCRIPT_START -->[\s\S]*?(?:<!-- CLOCK_QR_SCRIPT_END -->|</script>)", qr_html)
if not scr_m:
    for m in re.finditer(r"<script\b[^>]*>[\s\S]*?</script>", qr_html):
        if "_clockConnected" in m.group(0) or "clockQrOpenBtn" in m.group(0):
            scr_m = m
            break

if not (head_m and ui_m and scr_m):
    print("❌ QRブロック抽出エラー:", bool(head_m), bool(ui_m), bool(scr_m))
    raise SystemExit(1)

head_block = head_m.group(0)
ui_block = ui_m.group(0)
scr_block = scr_m.group(0)

# e92d085 のフレーム処理関数名と、末尾の requestAnimationFrame を取得
fn_m = re.search(
    r"(async\s+function\s+([A-Za-z0-9_]+)\s*\([^)]*\)\s*\{[\s\S]*?predictBoardProbs\s*\(\s*warpedRgba\s*\)[\s\S]*?\n\s*\})",
    base_html
)
frame_fn_name = fn_m.group(2) if fn_m else ""
raf_line = ""
if fn_m:
    after_pred = fn_m.group(0).split("predictBoardProbs", 1)[1]
    raf_m = re.search(r"(requestAnimationFrame\s*\([^)]+\)\s*;)", after_pred)
    if raf_m:
        raf_line = raf_m.group(1)

# scr_block が呼び出す関数名が e92d085 と異なる場合に自動で橋渡しする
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
    count=1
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

warp_pat = re.compile(r"((?:const|let)\s+warpedRgba\s*=\s*[^;\n]+;)")
if not warp_pat.search(base_html):
    print("❌ warpedRgba の生成箇所が見つかりませんでした")
    raise SystemExit(1)

new_html = warp_pat.sub(
    lambda m: m.group(1).replace("const ", "let ") + "\n" + hook_code,
    base_html,
    count=1
)
new_html = new_html.replace("</head>", head_block + "\n</head>", 1)
new_html = new_html.replace("</body>", ui_block + "\n" + scr_block_patched + "\n</body>", 1)

with open("index.html", "w", encoding="utf-8") as f:
    f.write(new_html)

ver = int(time.time())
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

print(f"✅ 組み込み完了！(フレーム関数: {frame_fn_name or '検出済'})")
