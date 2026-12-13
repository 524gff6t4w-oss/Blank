import os, subprocess, sys
import numpy as np
import torch
import torch.nn as nn
from torchvision import models
from PIL import Image
import onnxruntime as ort

if os.path.exists("shogi_model.onnx"):
    cur_mb = os.path.getsize("shogi_model.onnx") / 1024 / 1024
    print(f"現在のモデルサイズ: {cur_mb:.2f} MB")

img_size = 128
if subprocess.run("git show 12ebfce:shogi_model.onnx > /tmp/old_model.onnx 2>/dev/null", shell=True).returncode == 0:
    old_sess = ort.InferenceSession("/tmp/old_model.onnx")
    old_shape = old_sess.get_inputs()[0].shape
    old_mb = os.path.getsize("/tmp/old_model.onnx") / 1024 / 1024
    print(f"以前の高速モデル: {old_mb:.2f} MB | 入力形状: {old_shape}")
    if len(old_shape) == 4 and isinstance(old_shape[2], int):
        img_size = old_shape[2]

ckpt = torch.load("shogi_model.pth", map_location="cpu")
classes = ckpt["classes"]
model = models.resnet18(weights=None)
model.fc = nn.Linear(model.fc.in_features, len(classes))
model.load_state_dict(ckpt["model_state_dict"])
model.eval()

try:
    from torch.nn.utils.fusion import fuse_conv_bn_eval
    model.conv1 = fuse_conv_bn_eval(model.conv1, model.bn1)
    model.bn1 = nn.Identity()
    for layer in [model.layer1, model.layer2, model.layer3, model.layer4]:
        for block in layer:
            block.conv1 = fuse_conv_bn_eval(block.conv1, block.bn1)
            block.bn1 = nn.Identity()
            block.conv2 = fuse_conv_bn_eval(block.conv2, block.bn2)
            block.bn2 = nn.Identity()
            if block.downsample is not None:
                block.downsample[0] = fuse_conv_bn_eval(block.downsample[0], block.downsample[1])
                block.downsample[1] = nn.Identity()
    print("Conv+BatchNorm 層の統合: 完了")
except Exception as e:
    print(f"層統合スキップ: {e}")

fp32_path = "shogi_model_fp32.onnx"
dummy = torch.randn(1, 3, img_size, img_size)
export_kwargs = dict(
    export_params=True,
    opset_version=12,
    do_constant_folding=True,
    input_names=["input"],
    output_names=["output"],
    dynamic_axes={"input": {0: "batch_size"}, "output": {0: "batch_size"}},
)
try:
    torch.onnx.export(model, dummy, fp32_path, dynamo=False, **export_kwargs)
except TypeError:
    torch.onnx.export(model, dummy, fp32_path, **export_kwargs)

quant_path = "shogi_model_quant.onnx"
try:
    from onnxruntime.quantization import quantize_dynamic, QuantType
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "onnx"])
    from onnxruntime.quantization import quantize_dynamic, QuantType

quantize_dynamic(fp32_path, quant_path, weight_type=QuantType.QUInt8)

INITIAL = [
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
    ["empty", "rook",   "empty",  "empty","empty","empty","empty",  "bishop", "empty"],
    ["pawn",  "pawn",   "pawn",   "pawn", "pawn", "pawn", "pawn",   "pawn",   "pawn"],
    ["empty"]*9, ["empty"]*9, ["empty"]*9,
    ["pawn",  "pawn",   "pawn",   "pawn", "pawn", "pawn", "pawn",   "pawn",   "pawn"],
    ["empty", "bishop", "empty",  "empty","empty","empty","empty",  "rook",   "empty"],
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
]
mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

def check_acc(onnx_file):
    sess = ort.InferenceSession(onnx_file)
    in_name = sess.get_inputs()[0].name
    res = {}
    for label, folder in [("前の盤", "cells"), ("新盤1", "cells_new_sets/IMG_0437"), ("新盤2", "cells_extra3/IMG_0459")]:
        if not os.path.exists(folder):
            continue
        ok, tot = 0, 0
        for r in range(9):
            for c in range(9):
                p = f"{folder}/cell_{9-c}_{r+1}.jpg"
                if not os.path.exists(p): continue
                im = Image.open(p).convert("RGB").resize((img_size, img_size))
                arr = ((np.asarray(im, dtype=np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None, ...]
                pred = classes[int(np.argmax(sess.run(None, {in_name: arr})[0][0]))]
                tot += 1
                if pred == INITIAL[r][c]: ok += 1
        res[label] = (ok, tot)
    return res

acc = check_acc(quant_path)
all_ok = all(ok / tot >= 0.96 for ok, tot in acc.values() if tot > 0)

if all_ok:
    os.replace(quant_path, "shogi_model.onnx")
    if os.path.exists(fp32_path): os.remove(fp32_path)
else:
    os.replace(fp32_path, "shogi_model.onnx")
    if os.path.exists(quant_path): os.remove(quant_path)
    acc = check_acc("shogi_model.onnx")

new_mb = os.path.getsize("shogi_model.onnx") / 1024 / 1024
print(f"軽量化完了: shogi_model.onnx ({new_mb:.2f} MB)")
for k, (ok, tot) in acc.items():
    print(f"  {k}の正答率: {ok}/{tot} ({ok/tot*100:.1f}%)")
