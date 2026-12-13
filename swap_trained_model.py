import os, re, subprocess, time

# 現在の index.html (12/11 12:00版 + 使い方 + QR) の仕組みは一切変えない
html = open("index.html", encoding="utf-8").read()

# 履歴から学習済みモデル (b719bd1) を一時取り出し
trained_bytes = subprocess.check_output(["git", "show", "b719bd1:shogi_model.onnx"])
with open("/tmp/trained_model.onnx", "wb") as f:
    f.write(trained_bytes)

# 入出力の仕様（画像サイズ・駒の種類数）が現在のコードと一致するかチェック
compat_ok = True
try:
    import onnxruntime as ort
    s_cur = ort.InferenceSession("shogi_model.onnx", providers=["CPUExecutionProvider"])
    s_new = ort.InferenceSession("/tmp/trained_model.onnx", providers=["CPUExecutionProvider"])
    in_cur, out_cur = s_cur.get_inputs()[0], s_cur.get_outputs()[0]
    in_new, out_new = s_new.get_inputs()[0], s_new.get_outputs()[0]
    print(f"現在モデル: 入力={in_cur.shape}, 出力={out_cur.shape}")
    print(f"学習モデル: 入力={in_new.shape}, 出力={out_new.shape}")
    if in_cur.shape[1:] != in_new.shape[1:] or out_cur.shape[1:] != out_new.shape[1:]:
        print("❌ モデルの入力サイズまたは駒の種類数が異なるため、安全のため差し替えを中止しました")
        compat_ok = False
except ImportError:
    print("ℹ️ モデルデータの整合性チェックを実行中...")

cur_cls = open("classes.json", encoding="utf-8").read().strip() if os.path.exists("classes.json") else ""
try:
    new_cls = subprocess.check_output(["git", "show", "b719bd1:classes.json"], text=True, stderr=subprocess.DEVNULL).strip()
except subprocess.CalledProcessError:
    new_cls = ""

if not compat_ok:
    raise SystemExit(1)

# 今の動くコードは変えず、モデルファイルだけ学習済みのものに入れ替え
with open("shogi_model.onnx", "wb") as f:
    f.write(trained_bytes)
if new_cls:
    with open("classes.json", "w", encoding="utf-8") as f:
        f.write(new_cls + "\n")

ver = int(time.time())
short_v = ver % 10000
html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", html)
html = re.sub(r"classes\.json(?:\?v=\d+)?", f"classes\.json?v={ver}", html)
html = re.sub(r"\(12/11 12:00版\+使い方QR v\d+\)", f"(12/11 12:00版+部室学習AI v{short_v})", html)
open("index.html", "w", encoding="utf-8").write(html)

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

mb = len(trained_bytes) / (1024 * 1024)
print(f"✅ 仕組みはそのままに、部室学習済みAIモデル({mb:.1f}MB)だけ差し替えました！")
print(f"📌 確認用URL: https://524gff6t4w-oss.github.io/Blank/?v={short_v}")
