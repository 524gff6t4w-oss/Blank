import json, os, re
import numpy as np
import onnxruntime as ort
from PIL import Image

html = open("index.html", encoding="utf-8").read()
classes = json.load(open("classes.json", encoding="utf-8"))
sess = ort.InferenceSession("shogi_model.onnx")
inp = sess.get_inputs()[0]

INITIAL = [
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
    ["empty", "rook",   "empty",  "empty","empty","empty","empty",  "bishop", "empty"],
    ["pawn",  "pawn",   "pawn",   "pawn", "pawn", "pawn", "pawn",   "pawn",   "pawn"],
    ["empty"]*9, ["empty"]*9, ["empty"]*9,
    ["pawn",  "pawn",   "pawn",   "pawn", "pawn", "pawn", "pawn",   "pawn",   "pawn"],
    ["empty", "bishop", "empty",  "empty","empty","empty","empty",  "rook",   "empty"],
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
]

if os.path.exists("cells"):
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    ok_norm, ok_raw, tot = 0, 0, 0
    for r in range(9):
        for c in range(9):
            p = f"cells/cell_{9-c}_{r+1}.jpg"
            if not os.path.exists(p): continue
            im = Image.open(p).convert("RGB").resize((128, 128))
            a0 = (np.asarray(im, dtype=np.float32) / 255.0).transpose(2, 0, 1)[None, ...]
            a1 = ((np.asarray(im, dtype=np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None, ...]
            tot += 1
            if classes[int(np.argmax(sess.run(None, {inp.name: a0})[0][0]))] == INITIAL[r][c]: ok_raw += 1
            if classes[int(np.argmax(sess.run(None, {inp.name: a1})[0][0]))] == INITIAL[r][c]: ok_norm += 1
    print(f"=== 1. 初期局面81マス認識テスト ===\n  0-1正規化: {ok_raw}/{tot} | ImageNet正規化: {ok_norm}/{tot}")

print("\n=== 2. 記録判定ロジック (initializeSessionBoard / recordMoveFromWarped) ===")
for fn in ["initializeSessionBoard", "recordMoveFromWarped"]:
    m = re.search(rf"async function {fn}\b|function {fn}\b", html)
    if m:
        lines = html[m.start():m.start()+2200].splitlines()[:32]
        print(f"--- {fn} ---")
        for l in lines:
            print(" ", l[:85])
