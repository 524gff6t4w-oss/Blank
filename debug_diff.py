import os
import cv2
import numpy as np

def analyze_grid_diff():
    before_dir = "cells"
    after_dir = "cells_after"

    if not os.path.exists(before_dir) or not os.path.exists(after_dir):
        print("エラー: 'cells' または 'cells_after' フォルダが見つかりません。")
        return

    scores = np.zeros((9, 9))

    for row in range(1, 10):
        for col in range(9, 0, -1):
            r_idx = row - 1
            c_idx = 9 - col

            path_b = os.path.join(before_dir, f"cell_{col}_{row}.jpg")
            path_a = os.path.join(after_dir, f"cell_{col}_{row}.jpg")

            if not os.path.exists(path_b) or not os.path.exists(path_a):
                continue

            img_b = cv2.imread(path_b, cv2.IMREAD_GRAYSCALE)
            img_a = cv2.imread(path_a, cv2.IMREAD_GRAYSCALE)

            if img_b is None or img_a is None:
                continue

            if img_b.shape != img_a.shape:
                img_b = cv2.resize(img_b, (img_a.shape[1], img_a.shape[0]))

            # 中央領域のみ抽出
            h, w = img_b.shape
            margin_h, margin_w = int(h * 0.2), int(w * 0.2)
            crop_b = img_b[margin_h:h-margin_h, margin_w:w-margin_w]
            crop_a = img_a[margin_h:h-margin_h, margin_w:w-margin_w]

            blur_b = cv2.GaussianBlur(crop_b, (5, 5), 0)
            blur_a = cv2.GaussianBlur(crop_a, (5, 5), 0)

            diff = cv2.absdiff(blur_b, blur_a)
            score = np.mean(diff)
            scores[r_idx, c_idx] = score

    print("\n=================== 全マス差分スコアマップ (9x9) ===================")
    print("  ９    ８    ７    ６    ５    ４    ３    ２    １")
    for r_idx in range(9):
        row_str = ""
        for c_idx in range(9):
            row_str += f"{scores[r_idx, c_idx]:5.1f} "
        print(f"{row_str} │ {r_idx + 1}")
    print("====================================================================\n")

    print(f"・ (2, 7) の差分: {scores[6, 7]:.1f}")
    print(f"・ (2, 6) の差分: {scores[5, 7]:.1f}")
    print(f"・ (5, 9) の差分: {scores[8, 4]:.1f}")
    print(f"・ (6, 9) の差分: {scores[8, 3]:.1f}")

if __name__ == "__main__":
    analyze_grid_diff()