import os
import random
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms, models
from PIL import Image

# =========================================================
# 【大規模学習パラメータ設定】
BATCH_SIZE = 32
EPOCHS = 25              # 3,240枚 × 25周 = 延べ81,000枚分を学習
LEARNING_RATE = 0.0003
AUGMENT_PER_CELL = 20    # 1マスあたり20パターンのバリエーションを生成
# =========================================================

CLASSES = sorted(["pawn", "lance", "knight", "silver", "gold", "bishop", "rook", "king", "empty"])
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}

# 初期配置（1段目〜9段目 × 9筋〜1筋）
INITIAL_LAYOUT = [
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
    ["empty", "rook",   "empty",  "empty", "empty", "empty", "empty", "bishop", "empty"],
    ["pawn",  "pawn",   "pawn",   "pawn",  "pawn",  "pawn",  "pawn",  "pawn",   "pawn"],
    ["empty"] * 9,
    ["empty"] * 9,
    ["empty"] * 9,
    ["pawn",  "pawn",   "pawn",   "pawn",  "pawn",  "pawn",  "pawn",  "pawn",   "pawn"],
    ["empty", "bishop", "empty",  "empty", "empty", "empty", "empty", "rook",   "empty"],
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
]

# ▲2六歩 を指した後の配置（2七が空になり、2六に歩がある）
AFTER_26PAWN_LAYOUT = [row[:] for row in INITIAL_LAYOUT]
AFTER_26PAWN_LAYOUT[6][7] = "empty"  # 7段目・2筋 (col=2 -> index 7)
AFTER_26PAWN_LAYOUT[5][7] = "pawn"   # 6段目・2筋 (col=2 -> index 7)

# 格子線が入らない控えめなズレ・明るさ変化でバリエーション生成
aug_pil_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.RandomRotation(degrees=3),
    transforms.ColorJitter(brightness=0.3, contrast=0.3, saturation=0.2),
    transforms.RandomAffine(degrees=0, translate=(0.025, 0.025), scale=(0.97, 1.03)),
])

tensor_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

class MemoryShogiDataset(Dataset):
    def __init__(self, samples):
        self.samples = samples  # [(tensor, label_idx), ...]

    def __getitem__(self, idx):
        return self.samples[idx]

    def __len__(self):
        return len(self.samples)

def collect_augmented_samples():
    sources = []
    if os.path.exists("cells"):
        sources.append(("cells", INITIAL_LAYOUT))
    if os.path.exists("cells_after"):
        sources.append(("cells_after", AFTER_26PAWN_LAYOUT))

    if not sources:
        return [], []

    train_samples = []
    val_samples = []

    for folder, layout in sources:
        for r_idx in range(9):
            row = r_idx + 1
            for c_idx in range(9):
                col = 9 - c_idx
                img_path = os.path.join(folder, f"cell_{col}_{row}.jpg")
                if not os.path.exists(img_path):
                    continue

                label_name = layout[r_idx][c_idx]
                label_idx = CLASS_TO_IDX[label_name]
                base_img = Image.open(img_path).convert("RGB")

                # 素の画像はそのまま学習に入れる
                train_samples.append((tensor_transform(base_img), label_idx))

                # 1マスにつき20パターンの照明・微細ズレ画像を生成
                for i in range(AUGMENT_PER_CELL):
                    aug_img = aug_pil_transform(base_img)
                    t_img = tensor_transform(aug_img)
                    if i < 2:
                        val_samples.append((t_img, label_idx))
                    else:
                        train_samples.append((t_img, label_idx))

    return train_samples, val_samples

def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"使用デバイス: {device}")

    print("1. 盤面マス画像から3,200枚以上の学習データを自動生成中...")
    train_samples, val_samples = collect_augmented_samples()
    if not train_samples:
        print("エラー: 'cells' フォルダが見つかりません。先に record_move.py を1回実行してください。")
        return

    print(f"   ➔ 学習データ: {len(train_samples)}枚 / テストデータ: {len(val_samples)}枚")

    train_loader = DataLoader(MemoryShogiDataset(train_samples), batch_size=BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(MemoryShogiDataset(val_samples), batch_size=BATCH_SIZE, shuffle=False)

    try:
        model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
    except AttributeError:
        model = models.resnet18(pretrained=True)

    num_ftrs = model.fc.in_features
    model.fc = nn.Linear(num_ftrs, len(CLASSES))
    model = model.to(device)

    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=LEARNING_RATE)

    print("\n2. ResNet18 大規模学習開始...")
    for epoch in range(1, EPOCHS + 1):
        model.train()
        correct = 0
        total = 0

        for inputs, labels in train_loader:
            inputs, labels = inputs.to(device), labels.to(device)
            optimizer.zero_grad()
            outputs = model(inputs)
            loss = criterion(outputs, labels)
            loss.backward()
            optimizer.step()

            _, predicted = outputs.max(1)
            total += labels.size(0)
            correct += predicted.eq(labels).sum().item()

        train_acc = correct / total * 100

        model.eval()
        val_correct = 0
        val_total = 0
        with torch.no_grad():
            for inputs, labels in val_loader:
                inputs, labels = inputs.to(device), labels.to(device)
                outputs = model(inputs)
                _, predicted = outputs.max(1)
                val_total += labels.size(0)
                val_correct += predicted.eq(labels).sum().item()

        val_acc = val_correct / val_total * 100 if val_total > 0 else 0.0

        if epoch % 5 == 0 or epoch == 1:
            print(f"Epoch [{epoch:02d}/{EPOCHS}] Train Acc: {train_acc:.1f}% | Val Acc: {val_acc:.1f}%")

    model_save_path = "shogi_model.pth"
    torch.save({
        'model_state_dict': model.state_dict(),
        'classes': CLASSES
    }, model_save_path)

    print(f"\n学習完了！高精度AIモデルを保存しました: {model_save_path}")

if __name__ == "__main__":
    main()