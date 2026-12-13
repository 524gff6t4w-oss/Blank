import re, time

with open("index.html", "r", encoding="utf-8") as f:
    html = f.read()

new_html, n1 = re.subn(
    r"(Math\.abs\(\s*warpedRgba\[[^\]]+\]\s*-\s*cachedTensorRgba\[[^\]]+\]\s*\)\s*>\s*)(?:[3-9]|1[0-5])\b",
    r"\g<1>18",
    html
)

if n1 == 0:
    new_html, n1 = re.subn(
        r"(Math\.abs\([^)]+warpedRgba[^)]+\)\s*>\s*)(?:[3-9]|1[0-5])\b",
        r"\g<1>18",
        html
    )

sw_cleanup = """if ("serviceWorker" in navigator) {
  navigator.serviceWorker.getRegistrations().then(regs => regs.forEach(r => r.unregister()));
  if (window.caches) caches.keys().then(ks => ks.forEach(k => caches.delete(k)));
}"""
new_html, n2 = re.subn(
    r'if\s*\(\s*["\']serviceWorker["\']\s*in\s*navigator\s*\)\s*\{[\s\S]*?navigator\.serviceWorker\.register\([^)]+\)[\s\S]*?\}\s*\}',
    sw_cleanup,
    new_html,
    count=1
)

ver = int(time.time())
new_html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", new_html)

with open("index.html", "w", encoding="utf-8") as f:
    f.write(new_html)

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

print(f"✅ ノイズ閾値を18に調整しました（{n1}箇所）")
print(f"✅ Safariキャッシュ自動解除（v{ver}）を設定しました")
