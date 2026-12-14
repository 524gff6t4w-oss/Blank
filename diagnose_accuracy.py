import glob, os, re, subprocess

print("=== 1. クラス定義・前処理の差分チェック (d92bc33 vs b719bd1) ===")
diff_txt = subprocess.check_output(
    ["git", "diff", "d92bc33", "b719bd1", "--", "index.html", "classes.json"],
    text=True, stderr=subprocess.DEVNULL
)
for line in diff_txt.splitlines():
    if any(k in line.lower() for k in ["class", "label", "piece", "mean", "std", "255", "rgb", "bgr", "thresh", "conf", "prob", "crop", "margin"]):
        print(line[:110])

print("\n=== 2. リポジトリ内の学習スクリプト確認 ===")
scripts = glob.glob("*.py") + glob.glob("*.ipynb")
for s in scripts:
    if s not in ("restore_pre_training.py", "restore_howto_qr.py", "swap_trained_model.py", "diagnose_accuracy.py"):
        print(f"発見: {s}")
        txt = open(s, encoding="utf-8", errors="ignore").read()
        for m in re.findall(r".*(?:Normalize|ImageFolder|classes|shogi_model|255|RGB|BGR).*", txt)[:15]:
            print("  ", m.strip()[:100])

print("\n=== 3. 部室画像ファイル数とモデル出力テスト ===")
imgs = sorted(glob.glob("IMG_*.jpeg") + glob.glob("IMG_*.jpg"))
print(f"部室画像枚数: {len(imgs)}枚")
try:
    import numpy as np, onnxruntime as ort
    sess = ort.InferenceSession("shogi_model.onnx", providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name
    dummy = np.zeros((1, 3, 128, 128), dtype=np.float32)
    out = sess.run(None, {in_name: dummy})[0][0]
    print("ダミー入力時の出力値:", [round(float(x), 3) for x in out])
except Exception as e:
    print("推論チェックエラー:", e)
