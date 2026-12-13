import os, gc, time, shutil
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms, models
from PIL import Image

torch.set_num_threads(2)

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

PREV_6_LABELS = {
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

IMG_0461_LAYOUT = [
    ["lance", "PROMOTED", "empty", "gold", "empty", "silver", "PROMOTED", "empty", "PROMOTED"],
    ["empty", "PROMOTED", "PROMOTED", "empty", "PROMOTED", "empty", "king", "empty", "empty"],
    ["empty", "empty", "pawn", "pawn", "silver", "PROMOTED", "pawn", "empty", "knight"],
    ["PROMOTED", "empty", "empty", "empty", "empty", "empty", "empty", "empty", "empty"],
    ["empty", "pawn", "empty", "silver", "empty", "bishop", "knight", "pawn", "pawn"],
    ["pawn", "empty", "empty", "empty", "empty", "empty", "empty", "empty", "empty"],
    ["empty", "pawn", "empty", "pawn", "empty", "pawn", "PROMOTED", "pawn", "pawn"],
    ["empty", "empty", "PROMOTED", "empty", "gold", "empty", "PROMOTED", "PROMOTED", "empty"],
    ["lance", "PROMOTED", "empty", "gold", "king", "empty", "PROMOTED", "empty", "empty"],
]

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
    best_quad, best_score = None, -1
    for t1, t2 in [(30, 100), (50, 150), (20, 80)]:
        edges = cv2.dilate(cv2.Canny(blur, t1, t2), np.ones((5, 5), np.uint8), iterations=2)
        cnts, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for c in cnts:
            area = cv2.contourArea(c)
            if area < img_area * 0.22 or area > img_area * 0.80:
                continue
            approx = cv2.approxPolyDP(c, 0.02 * cv2.arcLength(c, True), True)
            if len(approx) == 4:
                quad = order_points(approx.reshape(4, 2).astype("float32"))
                avg_w = (np.linalg.norm(quad[1] - quad[0]) + np.linalg.norm(quad[2] - quad[3])) / 2.0
                avg_h = (np.linalg.norm(quad[3] - quad[0]) + np.linalg.norm(quad[2] - quad[1])) / 2.0
                if avg_h > 0 and 0.80 <= (avg_w / avg_h) <= 1.25:
                    cx, cy = quad.mean(axis=0)
                    score = area - np.hypot((cx - w / 2) / w, (cy - h / 2) / h) * img_area * 0.5
                    if score > best_score:
                        best_score, best_quad = score, quad
    if best_quad is None:
        side = min(w, h) * 0.78
        cx, cy = w * 0.50, h * 0.50
        best_quad = np.array([
            [cx - side * 0.48, cy - side * 0.52],
            [cx + side * 0.48, cy - side * 0.52],
            [cx + side * 0.48, cy + side * 0.52],
            [cx - side * 0.48, cy + side * 0.52],
        ], dtype="float32")
    return best_quad

def crop_if_needed(out_root, specs):
    res = []
    for key, cands, layout, rotate_cw in specs:
        sub = os.path.join(out_root, key)
        if not os.path.exists(os.path.join(sub, "cell_1_1.jpg")):
            fpath = next((p for p in cands if os.path.exists(p)), None)
            if not fpath:
                continue
            img = cv2.imread(fpath)
            if img is None:
                continue
            quad = find_board_quad(img)
            M = cv2.getPerspectiveTransform(quad, np.array([[0, 0], [900, 0], [900, 900], [0, 900]], dtype="float32"))
            warped = cv2.warpPerspective(img, M, (900, 900))
            if rotate_cw:
                warped = cv2.rotate(warped, cv2.ROTATE_90_CLOCKWISE)
            os.makedirs(sub, exist_ok=True)
            for r in range(9):
                for c in range(9):
                    cv2.imwrite(os.path.join(sub, f"cell_{9-c}_{r+1}.jpg"), warped[r*100:(r+1)*100, c*100:(c+1)*100])
        res.append((sub, layout))
    return res

class FastShogiDataset(Dataset):
    def __init__(self, items, repeats=1, augment=True):
        self.items = items
        self.repeats = repeats
        self.augment = augment
        self.aug_tf = transforms.Compose([
            transforms.Resize((128, 128)),
            transforms.RandomRotation(degrees=3),
            transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.2),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])
        self.base_tf = transforms.Compose([
            transforms.Resize((128, 128)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])
    def __len__(self):
        return len(self.items) * self.repeats
    def __getitem__(self, idx):
        img, label_idx = self.items[idx % len(self.items)]
        return (self.aug_tf(img) if self.augment else self.base_tf(img)), label_idx

def main():
    t0 = time.time()
    sources = []
    if os.path.exists("cells"):
        sources.append(("cells", INITIAL_LAYOUT))
    if os.path.exists("cells_after"):
        sources.append(("cells_after", AFTER_26PAWN_LAYOUT))

    specs_6 = [
        ("IMG_0437", ["IMG_0437.jpeg", "IMG_0437.jpg"], PREV_6_LABELS["IMG_0437"], False),
        ("IMG_0438", ["IMG_0438.jpeg", "IMG_0438.jpg"], PREV_6_LABELS["IMG_0438"], False),
        ("IMG_0444", ["IMG_0444.jpeg", "IMG_0444.jpg"], PREV_6_LABELS["IMG_0444"], False),
        ("IMG_0447", ["IMG_0447.jpeg", "IMG_0447.jpg"], PREV_6_LABELS["IMG_0447"], False),
        ("IMG_0445", ["IMG_0445.jpeg", "IMG_0445.jpg"], PREV_6_LABELS["IMG_0445"], False),
        ("IMG_0446_OR_0441", ["IMG_0446.jpeg", "IMG_0446.jpg", "IMG_0441.jpeg", "IMG_0441.jpg"], PREV_6_LABELS["IMG_0446_OR_0441"], False),
    ]
    specs_3 = [
        ("IMG_0461", ["IMG_0461.jpeg", "IMG_0461.jpg"], IMG_0461_LAYOUT, False),
        ("IMG_0460", ["IMG_0460.jpeg", "IMG_0460.jpg"], INITIAL_LAYOUT, True),
        ("IMG_0459", ["IMG_0459.jpeg", "IMG_0459.jpg"], INITIAL_LAYOUT, False),
    ]
    sources.extend(crop_if_needed("cells_new_sets", specs_6))
    sources.extend(crop_if_needed("cells_extra3", specs_3))

    base_items = []
    for folder, layout in sources:
        for r_idx in range(9):
            for c_idx in range(9):
                label_name = layout[r_idx][c_idx]
                if label_name not in CLASS_TO_IDX:
                    continue
                img_path = os.path.join(folder, f"cell_{9-c_idx}_{r_idx+1}.jpg")
                if os.path.exists(img_path):
                    with Image.open(img_path) as im:
                        base_items.append((im.convert("RGB").copy(), CLASS_TO_IDX[label_name]))

    print(f"準備完了: 全{len(base_items)}マス（高速転移学習モード開始）", flush=True)
    train_loader = DataLoader(FastShogiDataset(base_items, repeats=2, augment=True), batch_size=64, shuffle=True, num_workers=0)
    val_loader = DataLoader(FastShogiDataset(base_items, repeats=1, augment=False), batch_size=64, shuffle=False, num_workers=0)

    try:
        model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
    except AttributeError:
        model = models.resnet18(pretrained=True)
    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))

    # 前半の層を固定し、最終ブロック(layer4)と分類層(fc)のみを高速学習
    for name, param in model.named_parameters():
        if not (name.startswith("layer4") or name.startswith("fc")):
            param.requires_grad = False

    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(filter(lambda p: p.requires_grad, model.parameters()), lr=0.0008)

    epochs = 8
    for epoch in range(1, epochs + 1):
        ep_t0 = time.time()
        model.train()
        correct, total = 0, 0
        for inputs, labels in train_loader:
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()
            _, pred = outputs.max(1)
            total += labels.size(0)
            correct += pred.eq(labels).sum().item()
        gc.collect()
        model.eval()
        vc, vt = 0, 0
        with torch.no_grad():
            for inputs, labels in val_loader:
                _, pred = model(inputs).max(1)
                vt += labels.size(0)
                vc += pred.eq(labels).sum().item()
        print(f"Epoch [{epoch:02d}/{epochs}] ({time.time()-ep_t0:.1f}秒) Train: {correct/total*100:.1f}% | Val: {vc/vt*100:.1f}%", flush=True)

    torch.save({"model_state_dict": model.state_dict(), "classes": CLASSES}, "shogi_model.pth")
    model.eval()
    torch.onnx.export(
        model, torch.randn(1, 3, 128, 128), "shogi_model.onnx",
        export_params=True, opset_version=12, do_constant_folding=True,
        input_names=["input"], output_names=["output"],
        dynamic_axes={"input": {0: "batch_size"}, "output": {0: "batch_size"}},
    )
    print(f"ONNX_EXPORT_SUCCESS: 合計 {time.time()-t0:.1f}秒で完了！", flush=True)

if __name__ == "__main__":
    main()
