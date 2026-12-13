import re, subprocess, time

orig_model = subprocess.check_output(["git", "rev-parse", "e92d085:shogi_model.onnx"], text=True).strip()
logs = subprocess.check_output(
    ["git", "log", "--reverse", "--format=%H|%ad|%s", "--date=format:%m/%d %H:%M"],
    text=True
).splitlines()

print("=== 学習前のモデルを使っていた履歴 ===")
pre_train_commits = []
for line in logs:
    sha, dt, msg = line.split("|", 2)
    try:
        m_hash = subprocess.check_output(
            ["git", "rev-parse", f"{sha}:shogi_model.onnx"],
            text=True, stderr=subprocess.DEVNULL
        ).strip()
    except subprocess.CalledProcessError:
        continue
    if m_hash != orig_model:
        break
    pre_train_commits.append((sha, dt, msg))
    print(f"  {sha[:7]} ({dt}) : {msg[:42]}")

if not pre_train_commits:
    print("❌ 履歴の取得に失敗しました")
    raise SystemExit(1)

best_sha, best_dt, best_msg = pre_train_commits[-1]
subprocess.run(["git", "checkout", best_sha, "--", "index.html", "shogi_model.onnx"], check=True)
subprocess.run(["git", "checkout", best_sha, "--", "classes.json"], stderr=subprocess.DEVNULL)

html = open("index.html", encoding="utf-8").read()
ver = int(time.time())
short_v = ver % 10000
html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", html)
html = re.sub(r"classes\.json(?:\?v=\d+)?", f"classes.json?v={ver}", html)
html = html.replace("✅ AIモデル準備完了！", f"✅ 学習前ベスト版(v{short_v})準備完了！")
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

print(f"\n✅ 学習前の最終版 {best_sha[:7]} ({best_dt}) に完全復元しました！")
print(f"📌 確認用URL: https://524gff6t4w-oss.github.io/Blank/?v={short_v}")
