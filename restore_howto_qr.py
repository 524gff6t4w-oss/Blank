import re, subprocess, time

# 1. 12/11 12:00版 (d92bc33) をベースにする
subprocess.run(["git", "checkout", "--", "."], check=True)
subprocess.run(["git", "checkout", "d92bc33", "--", "."], check=True)

# 2. 対局時計Webアプリなど、357dea5〜12ebfce で新規追加されたファイルを復元
added_files = subprocess.check_output(
    ["git", "diff", "--diff-filter=A", "--name-only", "357dea5", "12ebfce"],
    text=True
).splitlines()
for fn in added_files:
    fn = fn.strip()
    if fn and fn != "sw.js":
        subprocess.run(["git", "checkout", "12ebfce", "--", fn], check=True)
        print(f"✅ 時計関連ファイル復元: {fn}")

# 3. 使い方の説明書き (f02f396 -> 357dea5) を反映
diff_howto = subprocess.check_output(["git", "diff", "f02f396", "357dea5", "--", "index.html"], text=True)
res1 = subprocess.run(["git", "apply", "--3way"], input=diff_howto, text=True)
if res1.returncode != 0:
    print("❌ 使い方の説明書きの適用で競合が発生しました")
    raise SystemExit(1)
print("✅ 使い方の説明書き（How-Toモーダル）を復元しました")

# 4. QRコード連携＆時計押下約130ms前解析 (357dea5 -> 12ebfce) を反映
diff_qr = subprocess.check_output(["git", "diff", "357dea5", "12ebfce", "--", "index.html"], text=True)
res2 = subprocess.run(["git", "apply", "--3way"], input=diff_qr, text=True)
if res2.returncode != 0:
    print("❌ QRコード連携の適用で競合が発生しました")
    raise SystemExit(1)
print("✅ QRコード連携＆時計連動モードを復元しました")

html = open("index.html", encoding="utf-8").read()
if "<<<<<<<" in html:
    print("❌ マージ競合マーカーが残っています")
    raise SystemExit(1)

# 5. モデル一致確認＆キャッシュ更新
m_now = subprocess.check_output(["git", "hash-object", "shogi_model.onnx"], text=True).strip()
m_orig = subprocess.check_output(["git", "rev-parse", "d92bc33:shogi_model.onnx"], text=True).strip()
assert m_now == m_orig, "AIモデルが12/11 12:00版と一致しません"

ver = int(time.time())
short_v = ver % 10000
html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", html)
html = re.sub(r"classes\.json(?:\?v=\d+)?", f"classes.json?v={ver}", html)
html = html.replace("✅ AIモデル準備完了！", f"✅ AIモデル準備完了！(12/11 12:00版+使い方QR v{short_v})")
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

print(f"📌 確認用URL: https://524gff6t4w-oss.github.io/Blank/?v={short_v}")
