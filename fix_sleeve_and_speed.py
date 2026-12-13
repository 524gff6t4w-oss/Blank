import re, time

with open("index.html", "r", encoding="utf-8") as f:
    html = f.read()

sleeve_fixes = 0
m_sv = re.search(r"袖輪郭[^$\n]{0,12}\$\{\s*([A-Za-z0-9_.$]+)\s*\}", html)
if m_sv:
    sv_var = re.escape(m_sv.group(1))
    html, c1 = re.subn(
        rf"\b{sv_var}\s*(?:>\s*(?:0|1|baseSleeveThresh)|>=\s*(?:1|2|baseSleeveThresh))",
        f"{m_sv.group(1)} > 4",
        html
    )
    sleeve_fixes += c1

html, c2 = re.subn(
    r"(baseSleeveThresh\s*=\s*)([^;\n]+);",
    r"\g<1>Math.max(5.0, \2);",
    html
)
sleeve_fixes += c2

speed_fixes = 0
html, s1 = re.subn(r"\.slice\(\s*0\s*,\s*16\s*\)", ".slice(0, 5)", html)
speed_fixes += s1

html, s2 = re.subn(r"Math\.min\(\s*16\s*,", "Math.min(5,", html)
speed_fixes += s2

html, s3 = re.subn(
    r"\b((?:max|MAX_|top|TOP_|cell|CELL_|infer|INFER_|cand|CAND_)[A-Za-z0-9_]*\s*=\s*)16\b",
    r"\g<1>5",
    html
)
speed_fixes += s3

ver = int(time.time())
html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", html)

with open("index.html", "w", encoding="utf-8") as f:
    f.write(html)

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

print(f"✅ 袖輪郭の誤判定を緩和しました（{sleeve_fixes}箇所）")
print(f"✅ AI判定マスの上限を 16マス → 5マス に変更しました（{speed_fixes}箇所）")
