import json
import torch
import torch.nn as nn
from torchvision import models

MODEL_PATH = "shogi_model.pth"
ONNX_PATH = "shogi_model.onnx"
CLASSES_PATH = "classes.json"

checkpoint = torch.load(MODEL_PATH, map_location="cpu")
classes = checkpoint["classes"]

model = models.resnet18(weights=None)
model.fc = nn.Linear(model.fc.in_features, len(classes))
model.load_state_dict(checkpoint["model_state_dict"])
model.eval()

dummy_input = torch.randn(1, 3, 128, 128)
export_kwargs = dict(
    input_names=["input"],
    output_names=["output"],
    dynamic_axes={"input": {0: "batch"}, "output": {0: "batch"}},
    opset_version=17,
)

try:
    torch.onnx.export(model, dummy_input, ONNX_PATH, dynamo=False, **export_kwargs)
except TypeError:
    torch.onnx.export(model, dummy_input, ONNX_PATH, **export_kwargs)

with open(CLASSES_PATH, "w", encoding="utf-8") as f:
    json.dump(classes, f, ensure_ascii=False, indent=2)

# 81マス一括推論の動作確認
import onnxruntime as ort
import numpy as np

sess = ort.InferenceSession(ONNX_PATH)
out = sess.run(None, {"input": np.zeros((81, 3, 128, 128), dtype=np.float32)})[0]
print(f"変換成功！ {ONNX_PATH} (出力サイズ: {out.shape}) と {CLASSES_PATH} を作成しました。")
