import json, os, re, time
import numpy as np, onnxruntime as ort
from PIL import Image

classes = json.load(open("classes.json", encoding="utf-8"))
sess = ort.InferenceSession("shogi_model.onnx")
inp = sess.get_inputs()[0]
mb = os.path.getsize("shogi_model.onnx") / 1024 / 1024
print(f"復元モデル: {mb:.2f}MB | 入力:{inp.shape}")

INITIAL = [
    ["lance","knight","silver","gold","king","gold","silver","knight","lance"],
    ["empty","rook","empty","empty","empty","empty","empty","bishop","empty"],
    ["pawn"]*9, ["empty"]*9, ["empty"]*9, ["empty"]*9, ["pawn"]*9,
    ["empty","bishop","empty","empty","empty","empty","empty","rook","empty"],
    ["lance","knight","silver","gold","king","gold","silver","knight","lance"],
]
if os.path.exists("cells"):
    mean = np.array([0.485, 0.456, 0.406], np.float32)
    std = np.array([0.229, 0.224, 0.225], np.float32)
    ok0, ok1, tot = 0, 0, 0
    for r in range(9):
        for c in range(9):
            p = f"cells/cell_{9-c}_{r+1}.jpg"
            if not os.path.exists(p): continue
            im = Image.open(p).convert("RGB").resize((128, 128))
            a0 = (np.asarray(im, np.float32) / 255.0).transpose(2, 0, 1)[None, ...]
            a1 = ((np.asarray(im, np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None, ...]
            tot += 1
            if classes[int(np.argmax(sess.run(None, {inp.name: a0})[0][0]))] == INITIAL[r][c]: ok0 += 1
            if classes[int(np.argmax(sess.run(None, {inp.name: a1})[0][0]))] == INITIAL[r][c]: ok1 += 1
    print(f"81マス認識率 -> 0-1正規化:{ok0}/{tot} | ImageNet正規化:{ok1}/{tot}")

html = open("index.html", encoding="utf-8").read()
m = re.search(r"async function predictBoardProbs\b", html)
if m:
    print("--- predictBoardProbs ---")
    for l in html[m.start():m.start()+1400].splitlines()[:14]:
        if l.strip(): print(" ", l.strip()[:76])

ver = int(time.time())
html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", html)
open("index.html", "w", encoding="utf-8").write(html)
