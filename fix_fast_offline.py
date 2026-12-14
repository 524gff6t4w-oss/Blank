import re, subprocess, time

cur_html = open("index.html", encoding="utf-8").read()
d9_html = subprocess.check_output(["git", "show", "d92bc33:index.html"], text=True)
b7_html = subprocess.check_output(["git", "show", "b719bd1:index.html"], text=True)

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

# 1. predictBoardProbs を 12/11 12:00版 (d92bc33) の高速版に戻す
d9_fn = extract_fn(d9_html, "predictBoardProbs")
cur_fn = extract_fn(cur_html, "predictBoardProbs")
if d9_fn and cur_fn:
    # b719bd1 で ImageNet 正規化 (0.485 等) を使っていた場合のみ数値計算だけ合わせる
    b7_fn = extract_fn(b7_html, "predictBoardProbs") or ""
    if "0.485" in b7_fn and "0.485" not in d9_fn:
        d9_fn = re.sub(
            r"\(\s*r\s*/\s*255(?:\.0)?\s*\)",
            "((r / 255.0 - 0.485) / 0.229)",
            d9_fn,
        )
        d9_fn = re.sub(
            r"\(\s*g\s*/\s*255(?:\.0)?\s*\)",
            "((g / 255.0 - 0.456) / 0.224)",
            d9_fn,
        )
        d9_fn = re.sub(
            r"\(\s*b\s*/\s*255(?:\.0)?\s*\)",
            "((b / 255.0 - 0.406) / 0.225)",
            d9_fn,
        )
    cur_html = cur_html.replace(cur_fn, d9_fn, 1)

# 2. 解析マス上限が 16 になっていたら元の少ないマス数 (4) に戻す
cur_html = re.sub(r"\b16\b(?=\s*(?:;|,|\)|\]|\s*//.*マス|\s*//.*cell))", "4", cur_html)

ver = int(time.time())
short_v = ver % 10000
cur_html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", cur_html)
cur_html = re.sub(r"\(12/11 12:00版\+[^)]+\)", f"(12/11 12:00版+高速部室AI v{short_v})", cur_html)
open("index.html", "w", encoding="utf-8").write(cur_html)

# 3. オフラインでも高速WASM・モデル・画面をそのまま使えるキャッシュ用 sw.js を生成
cdn_urls = re.findall(r'https://[^\s"\']+ort[^\s"\']*', cur_html)
extra_assets = ", ".join(f'"{u}"' for u in dict.fromkeys(cdn_urls))
if extra_assets:
    extra_assets = ", " + extra_assets

with open("sw.js", "w", encoding="utf-8") as f:
    f.write(f"""const CACHE_NAME = "shogi-fast-v{ver}";
const ASSETS = ["./", "./index.html", "./shogi_model.onnx?v={ver}"{extra_assets}];

self.addEventListener("install", (e) => {{
  self.skipWaiting();
  e.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.allSettled(ASSETS.map((url) => cache.add(url)))
    )
  );
}});

self.addEventListener("activate", (e) => {{
  e.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
}});

self.addEventListener("fetch", (e) => {{
  if (e.request.method !== "GET") return;
  e.respondWith(
    caches.match(e.request, {{ ignoreSearch: false }}).then((cached) => {{
      if (cached) return cached;
      return fetch(e.request).then((res) => {{
        if (res && (res.status === 200 || res.type === "opaque")) {{
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(e.request, copy));
        }}
        return res;
      }}).catch(() => caches.match("./index.html"));
    }})
  );
}});
""")

print(f"✅ 16マス解析を解除し、高速版 predictBoardProbs + オフライン高速キャッシュ(v{short_v})に更新しました！")
