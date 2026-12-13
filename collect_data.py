import os
import shutil

# 平手初期配置 (1段目〜9段目 × 9筋〜1筋)
BOARD_LAYOUT = [
    # 1段目 (後手)
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
    # 2段目 (82:飛車, 22:角行)
    ["empty", "rook", "empty", "empty", "empty", "empty", "empty", "bishop", "empty"],
    # 3段目 (後手歩)
    ["pawn"] * 9,
    # 4段目
    ["empty"] * 9,
    # 5段目
    ["empty"] * 9,
    # 6段目
    ["empty"] * 9,
    # 7段目 (先手歩)
    ["pawn"] * 9,
    # 8段目 (88:角行, 28:飛車)
    ["empty", "bishop", "empty", "empty", "empty", "empty", "empty", "rook", "empty"],
    # 9段目 (先手)
    ["lance", "knight", "silver", "gold", "king", "gold", "silver", "knight", "lance"],
]

def setup_dataset():
    cells_dir = "cells"
    dataset_dir = "dataset"

    if not os.path.exists(cells_dir):
        print("エラー: 'cells/' が見つかりません。先に app.py を実行してください。")
        return

    if os.path.exists(dataset_dir):
        shutil.rmtree(dataset_dir)

    all_labels = {"lance", "knight", "silver", "gold", "king", "bishop", "rook", "pawn", "empty"}
    for label in all_labels:
        os.makedirs(os.path.join(dataset_dir, label), exist_ok=True)

    copied_count = 0
    for r_idx in range(9):       # 0..8 (1段目〜9段目)
        row = r_idx + 1         # 1..9
        for c_idx in range(9):   # 0..8 (9筋〜1筋)
            col = 9 - c_idx     # 9..1

            filename = f"cell_{col}_{row}.jpg"
            src_path = os.path.join(cells_dir, filename)

            if not os.path.exists(src_path):
                filename_alt = f"cell_{row}_{col}.jpg"
                src_path = os.path.join(cells_dir, filename_alt)
                if not os.path.exists(src_path):
                    continue

            label = BOARD_LAYOUT[r_idx][c_idx]
            dest_folder = os.path.join(dataset_dir, label)
            existing_files = len(os.listdir(dest_folder))
            dest_filename = f"{label}_{existing_files + 1:04d}.jpg"
            dest_path = os.path.join(dest_folder, dest_filename)

            shutil.copy(src_path, dest_path)
            copied_count += 1

    print(f"--- 処理完了 ---")
    print(f"合計 {copied_count} 枚の画像を 'dataset/' へ正確に振り分けました。")

if __name__ == "__main__":
    setup_dataset()