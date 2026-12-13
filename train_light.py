import os, gc
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms, models
from PIL import Image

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

class OnTheFlyShogiDataset(Dataset):
    def __init__(self, items, repeats=1, augment=True):
        self.items = items
        self.repeats = repeats
        self.augment = augment
        self.aug_tf = transforms.Compose([
            transforms.Resize((128, 128)),
            transforms.RandomRotation(degrees=3),
            transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.2),
            transforms.RandomAffine(degrees=0, translate=(0.025, 0.025), scale=(0.97, 1.03)),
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
        tensor = self.aug_tf(img) if self.augment else self.base_tf(img)
        return tensor, label_idx

def main():
    sources = []
    if os.path.exists("cells"):
        sources.append(("cells", INITIAL_LAYOUT))
    if os.path.exists("cells_after"):
        sources.append(("cells_after", AFTER_26PAWN_LAYOUT))
    for key, layout in NEW_BOARD_LABELS.items():
        sub_dir = os.path.join("cells_new_sets", key)
        if os.path.exists(sub_dir):
            sources.append((sub_dir, layout))

    base_items = []
    for folder, layout in sources:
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
                with Image.open(img_path) as im:
                    base_items.append((im.convert("RGB").copy(), CLASS_TO_IDX[label_name]))

    print(f"元マス画像読み込み完了: {len(base_items)}枚（省メモリモードで学習開始）")
    if not base_items:
        print("エラー: 学習用画像が見つかりません。")
        return

    train_ds = OnTheFlyShogiDataset(base_items, repeats=10, augment=True)
    val_ds = OnTheFlyShogiDataset(base_items, repeats=1, augment=False)
    train_loader = DataLoader(train_ds, batch_size=32, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_ds, batch_size=32, shuffle=False, num_workers=0)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    try:
        model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
    except AttributeError:
        model = models.resnet18(pretrained=True)

    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    model = model.to(device)

    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=0.0004)

    epochs = 15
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
        gc.collect()
        if epoch % 3 == 0 or epoch == 1 or epoch == epochs:
            model.eval()
            vc, vt = 0, 0
            with torch.no_grad():
                for inputs, labels in val_loader:
                    inputs, labels = inputs.to(device), labels.to(device)
                    _, pred = model(inputs).max(1)
                    vt += labels.size(0)
                    vc += pred.eq(labels).sum().item()
            print(f"Epoch [{epoch:02d}/{epochs}] Train: {correct/total*100:.1f}% | Val: {vc/vt*100:.1f}%", flush=True)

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
    print("ONNX_EXPORT_SUCCESS: shogi_model.onnx updated", flush=True)

if __name__ == "__main__":
    main()
