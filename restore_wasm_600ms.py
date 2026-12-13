import re, shutil, subprocess, time

orig = subprocess.check_output(["git", "show", "e92d085:index.html"], text=True)
print("=== 1. 最初の600ms版 (e92d085) の initAI & predictBoardProbs ===")
for fn in ["initAI", "predictBoardProbs"]:
    m = re.search(rf"async function {fn}\b", orig)
    if m:
        print(f"--- e92d085: {fn} ---")
        for l in orig[m.start():m.start()+2200].splitlines()[:32]:
            if l.strip():
                print(" ", l.rstrip()[:82])

with open("index.html", "r", encoding="utf-8") as f:
    html = f.read()

shutil.copy2("index.html", "index.html.bak_before_wasm")

new_html, n = re.subn(
    r'executionProviders\s*:\s*\[\s*["\']webgl["\'](?:\s*,\s*["\']wasm["\'])?\s*\]',
    'executionProviders: ["wasm"]',
    html
)

ver = int(time.time())
new_html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", new_html)

with open("index.html", "w", encoding="utf-8") as f:
    f.write(new_html)
print(f"\n✅ executionProviders を e92d085 と同じ [\"wasm\"] に戻しました ({n}箇所更新)")

with open("sw.js", "r", encoding="utf-8") as f:
    sw = f.read()
sw = re.sub(r'CACHE_NAME\s*=\s*"[^"]+"', f'CACHE_NAME = "shogi-ai-recorder-v{ver}"', sw)
with open("sw.js", "w", encoding="utf-8") as f:
    f.write(sw)
print(f"✅ キャッシュ名を v{ver} に更新しました")
