import json, os, subprocess
import numpy as np
import onnxruntime as ort
from PIL import Image

print("=== 1. 直近のコミットと変更ファイル ===")
print(subprocess.check_output(["git", "log", "-n", "6", "--stat", "--oneline"], text=True).strip())

print("\n=== 2. classes.json と shogi_model.onnx の一致確認 ===")
with open("classes.json", "r", encoding="utf-8") as f:
    classes = json.load(f)
print(f"現在の classes.json ({len(classes)}個): {classes}")

try:
    old_cls = json.loads(subprocess.check_output(["git", "show", "12ebfce:classes.json"], text=True))
    print(f"12ebfce の classes.json ({len(old_cls)}個): {old_cls}")
    if old_cls != classes:
        print("⚠️ 警告: classes.json が 12ebfce と一致していません！")
except Exception as e:
    print("12ebfce の classes.json 取得不可:", e)

sess = ort.InferenceSession("shogi_model.onnx")
inp = sess.get_inputs()[0]
out = sess.get_outputs()[0]
print(f"ONNX 入力: {inp.name} {inp.shape} | 出力: {out.name} {out.shape}")

if os.path.exists("cells/cell_5_5.jpg"):
    sz = inp.shape[2] if isinstance(inp.shape[2], int) else 128
    im = Image.open("cells/cell_5_5.jpg").convert("RGB").resize((sz, sz))
    arr01 = (np.asarray(im, dtype=np.float32) / 255.0).transpose(2, 0, 1)[None, ...]
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    arr_norm = ((np.asarray(im, dtype=np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None, ...]
    p01 = sess.run(None, {inp.name: arr01})[0][0]
    pnorm = sess.run(None, {inp.name: arr_norm})[0][0]
    print(f"テスト(5五・空きマス) [0-1正規化]: {classes[int(np.argmax(p01))]} | [ImageNet正規化]: {classes[int(np.argmax(pnorm))]}")
