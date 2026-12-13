import os, glob, numpy as np
from PIL import Image

CLASSES = sorted(["pawn", "lance", "knight", "silver", "gold", "bishop", "rook", "king", "empty"])
INITIAL = [
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
    ["empty", "rook",   "empty",  "empty","empty","empty","empty",  "bishop", "empty"],
    ["pawn",  "pawn",   "pawn",   "pawn", "pawn", "pawn", "pawn",   "pawn",   "pawn"],
    ["empty"]*9, ["empty"]*9, ["empty"]*9,
    ["pawn",  "pawn",   "pawn",   "pawn", "pawn", "pawn", "pawn",   "pawn",   "pawn"],
    ["empty", "bishop", "empty",  "empty","empty","empty","empty",  "rook",   "empty"],
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
]

for f in glob.glob("shogi_model.onnx*"):
    print(f"ファイル: {f} ({os.path.getsize(f)/1024/1024:.2f} MB)")

try:
    import onnxruntime as ort
    sess = ort.InferenceSession("shogi_model.onnx")
    in_name = sess.get_inputs()[0].name
    print("ONNX形式チェック: OK")
except Exception as e:
    print(f"ONNX形式エラー: {e}")
    raise SystemExit

mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

def eval_folder(folder, layout):
    ok, total, wrongs = 0, 0, []
    for r in range(9):
        for c in range(9):
            p = f"{folder}/cell_{9-c}_{r+1}.jpg"
            if not os.path.exists(p): continue
            im = Image.open(p).convert("RGB").resize((128, 128))
            arr = ((np.asarray(im, dtype=np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None, ...]
            pred = CLASSES[int(np.argmax(sess.run(None, {in_name: arr})[0][0]))]
            ans = layout[r][c]
            total += 1
            if pred == ans: ok += 1
            else: wrongs.append(f"{9-c}{r+1}:{ans}->{pred}")
    return ok, total, wrongs

if os.path.exists("cells"):
    ok, tot, w = eval_folder("cells", INITIAL)
    print(f"前の盤(cells): {ok}/{tot} ({ok/tot*100:.1f}%) 誤り={w[:5]}")
else:
    print("前の盤(cells): フォルダなし")

for sub in ["cells_new_sets/IMG_0437", "cells_extra3/IMG_0459"]:
    if os.path.exists(sub):
        ok, tot, _ = eval_folder(sub, INITIAL)
        print(f"新盤({sub.split('/')[-1]}): {ok}/{tot} ({ok/tot*100:.1f}%)")
