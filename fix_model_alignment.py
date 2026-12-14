import re, subprocess, time

cur_html = open("index.html", encoding="utf-8").read()
b7_html = subprocess.check_output(["git", "show", "b719bd1:index.html"], text=True)

changed = []

# 1. 駒ラベル配列の並び順が学習時(b719bd1)と異なる場合は同期
for var_name in ["CLASSES", "PIECE_CLASSES", "LABELS", "IDX_TO_CLASS"]:
    m_b7 = re.search(rf"((?:const|let|var)\s+{var_name}\s*=\s*\[[^\]]+\]\s*;?)", b7_html)
    m_cur = re.search(rf"((?:const|let|var)\s+{var_name}\s*=\s*\[[^\]]+\]\s*;?)", cur_html)
    if m_b7 and m_cur and m_b7.group(1) != m_cur.group(1):
        cur_html = cur_html.replace(m_cur.group(1), m_b7.group(1), 1)
        changed.append(f"駒ラベル順({var_name})")

# 2. 学習時(b719bd1)の推論・前処理関数 (正規化 mean/std や切り抜き余白) を同期
fn_candidates = re.findall(r"function\s+(classify\w*|predict\w*|infer\w*|preprocess\w*|cellToTensor\w*)\s*\([^)]*\)\s*\{", b7_html)
def extract_fn(src, fn_name):
    m = re.search(rf"function\s+{fn_name}\s*\([^)]*\)\s*\{{", src)
    if not m:
        return None
    start = m.start()
    depth = 0
    for i in range(m.end() - 1, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return src[start:i+1]
    return None

for fn in dict.fromkeys(fn_candidates):
    b7_fn = extract_fn(b7_html, fn)
    cur_fn = extract_fn(cur_html, fn)
    if b7_fn and cur_fn and b7_fn != cur_fn:
        cur_html = cur_html.replace(cur_fn, b7_fn, 1)
        changed.append(f"前処理関数({fn})")

# 3. 定数 (MEAN / STD / CELL_MARGIN など) の差分同期
for const_name in ["MEAN", "STD", "IMG_MEAN", "IMG_STD", "CELL_MARGIN", "CROP_MARGIN", "PAD_RATIO"]:
    m_b7 = re.search(rf"((?:const|let|var)\s+{const_name}\s*=\s*[^;\n]+;?)", b7_html)
    m_cur = re.search(rf"((?:const|let|var)\s+{const_name}\s*=\s*[^;\n]+;?)", cur_html)
    if m_b7 and m_cur and m_b7.group(1) != m_cur.group(1):
        cur_html = cur_html.replace(m_cur.group(1), m_b7.group(1), 1)
        changed.append(f"定数({const_name})")

ver = int(time.time())
short_v = ver % 10000
cur_html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", cur_html)
cur_html = re.sub(r"\(12/11 12:00版\+[^)]+\)", f"(12/11 12:00版+部室AI調整済 v{short_v})", cur_html)
open("index.html", "w", encoding="utf-8").write(cur_html)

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

if changed:
    print("✅ 調整完了！自動修正した項目:", ", ".join(changed))
else:
    print("ℹ️ 前処理の計算式は学習時と一致していました（キャッシュのみ更新しました）")
