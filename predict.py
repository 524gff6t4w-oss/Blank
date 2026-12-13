import os
import torch
import torch.nn as nn
from PIL import Image
from torchvision import transforms

class ShogiPieceCNN(nn.Module):
    def __init__(self, num_classes):
        super(ShogiPieceCNN, self).__init__()
        self.features = nn.Sequential(
            nn.Conv2d(3, 32, kernel_size=3, padding=1),
            nn.BatchNorm2d(32),
            nn.ReLU(),
            nn.MaxPool2d(2, 2),
            
            nn.Conv2d(32, 64, kernel_size=3, padding=1),
            nn.BatchNorm2d(64),
            nn.ReLU(),
            nn.MaxPool2d(2, 2),
            
            nn.Conv2d(64, 128, kernel_size=3, padding=1),
            nn.BatchNorm2d(128),
            nn.ReLU(),
            nn.MaxPool2d(2, 2)
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(128 * 8 * 8, 128),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(128, num_classes)
        )

    def forward(self, x):
        x = self.features(x)
        x = self.classifier(x)
        return x

transform = transforms.Compose([
    transforms.Resize((64, 64)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.5, 0.5, 0.5], std=[0.5, 0.5, 0.5])
])

PIECE_NAMES = {
    "pawn": "歩", "lance": "香", "knight": "桂", "silver": "銀",
    "gold": "金", "bishop": "角", "rook": "飛", "king": "玉",
    "empty": " ・ "
}

SFEN_PIECE_MAP = {
    "pawn": "p", "lance": "l", "knight": "n", "silver": "s",
    "gold": "g", "bishop": "b", "rook": "r", "king": "k"
}

def generate_sfen(board_matrix, turn="b"):
    """
    board_matrix: 9x9の二次元配列 [1段目[9筋..1筋], ..., 9段目[9筋..1筋]]
    """
    sfen_rows = []
    for r_idx in range(9):
        row_data = board_matrix[r_idx]
        sfen_row = ""
        empty_count = 0
        
        for piece_type in row_data:
            if piece_type == "empty":
                empty_count += 1
            else:
                if empty_count > 0:
                    sfen_row += str(empty_count)
                    empty_count = 0
                
                char = SFEN_PIECE_MAP.get(piece_type, "")
                # 1〜4段目は後手(小文字)、5〜9段目は先手(大文字)
                if r_idx < 4:
                    sfen_row += char.lower()
                else:
                    sfen_row += char.upper()
                    
        if empty_count > 0:
            sfen_row += str(empty_count)
            
        sfen_rows.append(sfen_row)
        
    sfen_board = "/".join(sfen_rows)
    return f"{sfen_board} {turn} - 1"

def predict_board():
    model_path = "shogi_model.pth"
    if not os.path.exists(model_path):
        print("エラー: 'shogi_model.pth' が見つかりません。")
        return

    checkpoint = torch.load(model_path)
    classes = checkpoint['classes']
    
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = ShogiPieceCNN(num_classes=len(classes)).to(device)
    model.load_state_dict(checkpoint['model_state_dict'])
    model.eval()

    board_matrix = []

    print("\n=================== AI盤面認識結果（▲先手 / △後手） ===================")
    print("  ９   ８   ７   ６   ５   ４   ３   ２   １")
    
    for row in range(1, 10):
        row_str = ""
        row_pieces = []
        for col in range(9, 0, -1):
            filepath = f"cells/cell_{col}_{row}.jpg"
            if not os.path.exists(filepath):
                filepath_alt = f"cells/cell_{row}_{col}.jpg"
                if os.path.exists(filepath_alt):
                    filepath = filepath_alt
                else:
                    row_str += " ？？ "
                    row_pieces.append("empty")
                    continue

            img = Image.open(filepath).convert('RGB')
            input_tensor = transform(img).unsqueeze(0).to(device)

            with torch.no_grad():
                output = model(input_tensor)
                _, pred = output.max(1)
                class_name = classes[pred.item()]

            row_pieces.append(class_name)

            if class_name == "empty":
                symbol = " ・ "
            else:
                piece_char = PIECE_NAMES.get(class_name, class_name)
                prefix = "△" if row <= 4 else "▲"
                symbol = f"{prefix}{piece_char}"

            row_str += f" {symbol}"

        board_matrix.append(row_pieces)
        print(f"{row_str}  │ {row}")

    print("========================================================================\n")
    
    sfen_string = generate_sfen(board_matrix, turn="b")
    print("【生成されたSFEN文字列】")
    print(sfen_string)
    print("========================================================================\n")

if __name__ == "__main__":
    predict_board()