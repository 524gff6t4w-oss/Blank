import os, glob, random, shutil
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms, models
from PIL import Image

# 9クラス定義（既存モデルと完全一致）
CLASSES = sorted(["pawn", "lance", "knight", "silver", "gold", "bishop", "rook", "king", "empty"])
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}

INITIAL_LAYOUT = [
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
    ["empty", "rook",   "empty",  "empty","empty","empty","empty",  "bishop", "empty"],
    ["pawn",  "pawn",   "pawn",   "pawn", "pawn", "pawn", "pawn",   "pawn",   "pawn"],
    ["empty"] * 9,
    ["empty"] * 9,
    ["empty"] * 9,
    ["pawn",  "pawn",   "pawn",   "pawn", "pawn", "pawn", "pawn",   "pawn",   "pawn"],
    ["empty", "bishop", "empty",  "empty","empty","empty","empty",  "rook",   "empty"],
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
]

AFTER_26PAWN_LAYOUT = [row[:] for row in INITIAL_LAYOUT]
AFTER_26PAWN_LAYOUT[6][7] = "empty"
AFTER_26PAWN_LAYOUT[5][7] = "pawn"

# 新しい6枚の盤面正解ラベル（成駒は "PROMOTED" として学習除外し生駒8種+空の精度を保護）
NEW_BOARD_LABELS = {
    "IMG_0437": INITIAL_LAYOUT,
    "IMG_0438": [
        ["lance", "empty", "empty", "empty", "empty", "empty", "PROMOTED", "knight", "king"],
        ["empty", "empty", "PROMOTED", "empty", "empty", "empty", "empty", "silver", "lance"],
        ["empty", "PROMOTED", "empty", "gold", "PROMOTED", "pawn", "empty", "pawn", "pawn"],
        ["pawn", "empty", "gold", "empty", "empty", "empty", "pawn", "empty", "empty"],
        ["empty", "pawn", "empty", "empty", "bishop", "empty", "empty", "empty", "empty"],
        ["pawn", "empty", "empty", "pawn", "knight", "empty", "pawn", "silver", "empty"],
        ["empty", "empty", "PROMOTED", "empty", "PROMOTED", "pawn", "empty", "pawn", "pawn"],
        ["empty", "rook", "empty", "empty", "empty", "empty", "gold", "empty", "lance"],
        ["empty", "empty", "empty", "empty", "PROMOTED", "empty", "PROMOTED", "knight", "king"],
    ],
    "IMG_0444": [
        ["lance", "empty", "empty", "empty", "pawn", "king", "empty", "silver", "lance"],
        ["empty", "empty", "empty", "empty", "empty", "gold", "pawn", "empty", "empty"],
        ["empty", "empty", "empty", "empty", "empty", "silver", "knight", "pawn", "pawn"],
        ["pawn", "empty", "pawn", "empty", "empty", "silver", "pawn", "empty", "empty"],
        ["empty", "empty", "empty", "empty", "empty", "empty", "empty", "empty", "empty"],
        ["pawn", "empty", "empty", "pawn", "empty", "empty", "empty", "pawn", "empty"],
        ["lance", "PROMOTED", "pawn", "knight", "pawn", "empty", "empty", "empty", "empty"],
        ["empty", "rook", "empty", "gold", "empty", "empty", "PROMOTED", "empty", "empty"],
        ["king", "empty", "PROMOTED", "empty", "empty", "empty", "empty", "lance", "empty"],
    ],
    "IMG_0447": [
        ["lance", "empty", "empty", "pawn", "empty", "pawn", "empty", "empty", "lance"],
        ["knight", "empty", "pawn", "empty", "empty", "empty", "pawn", "king", "knight"],
        ["empty", "king", "empty", "pawn", "empty", "pawn", "empty", "silver", "bishop"],
        ["PROMOTED", "empty", "pawn", "empty", "gold", "gold", "PROMOTED", "empty", "gold"],
        ["empty", "empty", "pawn", "empty", "pawn", "empty", "empty", "empty", "empty"],
        ["PROMOTED", "empty", "empty", "silver", "PROMOTED", "empty", "PROMOTED", "empty", "empty"],
        ["empty", "PROMOTED", "PROMOTED", "pawn", "empty", "silver", "empty", "empty", "empty"],
        ["empty", "empty", "empty", "empty", "empty", "empty", "empty", "empty", "PROMOTED"],
        ["empty", "empty", "empty", "pawn", "empty", "empty", "empty", "PROMOTED", "empty"],
    ],
    "IMG_0445": [
        ["lance", "empty", "empty", "empty", "empty", "empty", "empty", "empty", "lance"],
        ["empty", "king", "gold", "empty", "empty", "empty", "empty", "empty", "empty"],
        ["empty", "silver", "knight", "gold", "empty", "empty", "empty", "pawn", "bishop"],
        ["pawn", "pawn", "pawn", "pawn", "empty", "empty", "empty", "empty", "pawn"],
        ["empty", "empty", "empty", "empty", "empty", "rook", "pawn", "pawn", "empty"],
        ["pawn", "pawn", "pawn", "silver", "rook", "empty", "pawn", "empty", "pawn"],
        ["empty", "silver", "knight", "pawn", "empty", "empty", "empty", "empty", "empty"],
        ["empty", "king", "gold", "empty", "empty", "empty", "empty", "empty", "empty"],
        ["lance", "empty", "empty", "empty", "bishop", "empty", "empty", "empty", "lance"],
    ],
    "IMG_0446_OR_0441": [
        ["lance", "knight", "empty", "gold", "empty", "empty", "PROMOTED", "empty", "empty"],
        ["empty", "king", "silver", "empty", "empty", "empty", "empty", "PROMOTED", "empty"],
        ["empty", "pawn", "pawn", "pawn", "empty", "empty", "empty", "empty", "empty"],
        ["pawn", "empty", "bishop", "empty", "empty", "pawn", "empty", "empty", "empty"],
        ["empty", "empty", "knight", "empty", "pawn", "empty", "empty", "empty", "empty"],
        ["pawn", "empty", "pawn", "empty", "empty", "gold", "pawn", "empty", "pawn"],
        ["empty", "pawn", "empty", "pawn", "pawn", "empty", "empty", "empty", "empty"],
        ["empty", "empty", "king", "empty", "empty", "empty", "empty", "empty", "empty"],
        ["lance", "knight", "empty", "PROMOTED", "empty", "PROMOTED", "empty", "empty", "empty"],
    ],
}

def order_points(pts):
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect

def find_board_quad(img):
    h, w = img.shape[:2]
    img_area = h * w
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (7, 7), 0)
    best_quad = None
    best_score = -1

    for t1, t2 in [(30, 100), (50, 150), (20, 80)]:
        edges = cv2.Canny(blur, t1, t2)
        edges = cv2.dilate(edges, np.ones((5, 5), np.uint8), iterations=2)
        cnts, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts:
            area = cv2.contourArea(c)
            if area < img_area * 0.22 or area > img_area * 0.80:
                continue
            peri = cv2.arcLength(c, True)
            approx = cv2.approxPolyDP(c, 0.02 * peri, True)
            if len(approx) == 4:
                quad = order_points(approx.reshape(4, 2).astype("float32"))
                top_w = np.linalg.norm(quad[1] - quad[0])
                bot_w = np.linalg.norm(quad[2] - quad[3])
                left_h = np.linalg.norm(quad[3] - quad[0])
                right_h = np.linalg.norm(quad[2] - quad[1])
                avg_w = (top_w + bot_w) / 2.0
                avg_h = (left_h + right_h) / 2.0
                if avg_h == 0 or avg_w == 0:
                    continue
                ratio = avg_w / avg_h
                if 0.78 <= ratio <= 1.28:
                    cx, cy = quad.mean(axis=0)
                    dist_center = np.hypot((cx - w / 2) / w, (cy - h / 2) / h)
                    score = area - dist_center * img_area * 0.5
                    if score > best_score:
                        best_score = score
                        best_quad = quad

    if best_quad is None:
        # フォールバック：盤は中央の略正方形領域に配置されている
        side = min(w, h) * 0.78
        cx, cy = w * 0.50, h * 0.50
        best_quad = np.array([
            [cx - side * 0.48, cy - side * 0.52],
            [cx + side * 0.48, cy - side * 0.52],
            [cx + side * 0.48, cy + side * 0.52],
            [cx - side * 0.48, cy + side * 0.52],
        ], dtype="float32")
    return best_quad

def extract_new_cells():
    out_root = "cells_new_sets"
    if os.path.exists(out_root):
        shutil.rmtree(out_root)
    os.makedirs(out_root, exist_ok=True)

    debug_thumbs = []
    extracted_list = []

    target_keys = [
        ("IMG_0437", ["IMG_0437.jpeg", "IMG_0437.jpg"]),
        ("IMG_0438", ["IMG_0438.jpeg", "IMG_0438.jpg"]),
        ("IMG_0444", ["IMG_0444.jpeg", "IMG_0444.jpg"]),
        ("IMG_0447", ["IMG_0447.jpeg", "IMG_0447.jpg"]),
        ("IMG_0445", ["IMG_0445.jpeg", "IMG_0445.jpg"]),
        ("IMG_0446_OR_0441", ["IMG_0446.jpeg", "IMG_0446.jpg", "IMG_0441.jpeg", "IMG_0441.jpg"]),
    ]

    for key, candidates in target_keys:
        found_path = next((p for p in candidates if os.path.exists(p)), None)
        if not found_path:
            continue
        img = cv2.imread(found_path)
        if img is None:
            continue
        quad = find_board_quad(img)
        dbg = img.copy()
        cv2.polylines(dbg, [quad.astype(np.int32)], True, (0, 255, 0), 12)
        debug_thumbs.append(cv2.resize(dbg, (320, 240)))

        dst = np.array([[0, 0], [900, 0], [900, 900], [0, 900]], dtype="float32")
        M = cv2.getPerspectiveTransform(quad, dst)
        warped = cv2.warpPerspective(img, M, (900, 900))

        sub_dir = os.path.join(out_root, key)
        os.makedirs(sub_dir, exist_ok=True)
        for r in range(9):
            for c in range(9):
                y1, y2 = r * 100, (r + 1) * 100
                x1, x2 = c * 100, (c + 1) * 100
                cell_img = warped[y1:y2, x1:x2]
                col_num = 9 - c
                row_num = r + 1
                cv2.imwrite(os.path.join(sub_dir, f"cell_{col_num}_{row_num}.jpg"), cell_img)
        extracted_list.append((sub_dir, NEW_BOARD_LABELS[key]))
        print(f"切り出し完了: {found_path} -> {sub_dir}")

    if debug_thumbs:
        cv2.imwrite("debug_new_boards.jpg", np.hstack(debug_thumbs))
    return extracted_list

class MemoryShogiDataset(Dataset):
    def __init__(self, samples):
        self.samples = samples
    def __getitem__(self, idx):
        return self.samples[idx]
    def __len__(self):
        return len(self.samples)

def main():
    extra_sources = extract_new_cells()
    sources = []
    if os.path.exists("cells"):
        sources.append(("cells", INITIAL_LAYOUT, 20))
    if os.path.exists("cells_after"):
        sources.append(("cells_after", AFTER_26PAWN_LAYOUT, 20))
    for folder, layout in extra_sources:
        sources.append((folder, layout, 25))

    if not sources:
        print("エラー: 学習用画像フォルダが見つかりません。")
        return

    aug_pil_transform = transforms.Compose([
        transforms.Resize((128, 128)),
        transforms.RandomRotation(degrees=3),
        transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.2),
        transforms.RandomAffine(degrees=0, translate=(0.025, 0.025), scale=(0.97, 1.03)),
    ])
    tensor_transform = transforms.Compose([
        transforms.Resize((128, 128)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])

    train_samples, val_samples = [], []
    new_cell_count = 0

    for folder, layout, aug_count in sources:
        is_new = folder.startswith("cells_new_sets")
        for r_idx in range(9):
            row = r_idx + 1
            for c_idx in range(9):
                col = 9 - c_idx
                label_name = layout[r_idx][c_idx]
                if label_name not in CLASS_TO_IDX:
                    continue
                img_path = os.path.join(folder, f"cell_{col}_{row}.jpg")
                if not os.path.exists(img_path):
                    continue
                if is_new:
                    new_cell_count += 1
                label_idx = CLASS_TO_IDX[label_name]
                base_img = Image.open(img_path).convert("RGB")
                train_samples.append((tensor_transform(base_img), label_idx))
                for i in range(aug_count):
                    aug_img = aug_pil_transform(base_img)
                    t_img = tensor_transform(aug_img)
                    if i < 2:
                        val_samples.append((t_img, label_idx))
                    else:
                        train_samples.append((t_img, label_idx))

    print(f"新規盤マス数: {new_cell_count}マス / 総学習データ: {len(train_samples)}枚 / 検証: {len(val_samples)}枚")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    train_loader = DataLoader(MemoryShogiDataset(train_samples), batch_size=32, shuffle=True)
    val_loader = DataLoader(MemoryShogiDataset(val_samples), batch_size=32, shuffle=False)

    try:
        model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
    except AttributeError:
        model = models.resnet18(pretrained=True)

    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    model = model.to(device)

    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=0.0003)

    epochs = 22
    for epoch in range(1, epochs + 1):
        model.train()
        correct, total = 0, 0
        for inputs, labels in train_loader:
            inputs, labels = inputs.to(device), labels.to(device)
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            _, pred = outputs.max(1)
            total += labels.size(0)
            correct += pred.eq(labels).sum().item()
        if epoch % 5 == 0 or epoch == 1 or epoch == epochs:
            model.eval()
            vc, vt = 0, 0
            with torch.no_grad():
                for inputs, labels in val_loader:
                    inputs, labels = inputs.to(device), labels.to(device)
                    _, pred = model(inputs).max(1)
                    vt += labels.size(0)
                    vc += pred.eq(labels).sum().item()
            print(f"Epoch [{epoch:02d}/{epochs}] Train: {correct/total*100:.1f}% | Val: {vc/vt*100:.1f}%")

    torch.save({"model_state_dict": model.state_dict(), "classes": CLASSES}, "shogi_model.pth")

    model.eval()
    model_cpu = model.to("cpu")
    dummy_input = torch.randn(1, 3, 128, 128)
    torch.onnx.export(
        model_cpu,
        dummy_input,
        "shogi_model.onnx",
        export_params=True,
        opset_version=12,
        do_constant_folding=True,
        input_names=["input"],
        output_names=["output"],
        dynamic_axes={"input": {0: "batch_size"}, "output": {0: "batch_size"}},
    )
    print("ONNX_EXPORT_SUCCESS: shogi_model.onnx updated")

if __name__ == "__main__":
    main()
