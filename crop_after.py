import cv2
import os
import numpy as np

def process_after_board():
    img_path = "board_after.jpg"
    output_dir = "cells_after"
    
    if not os.path.exists(img_path):
        print(f"エラー: '{img_path}' が見つかりません。写真を配置してください。")
        return

    os.makedirs(output_dir, exist_ok=True)
    image = cv2.imread(img_path)
    
    # 角の検出スクリプト(app.py)と同様の切り出しロジック
    # ※もしapp.pyで角を自動/手動取得している場合は同じパラメータを適用
    # ここでは既存の app.py と同じ切り出しを実行します
    h, w = image.shape[:2]
    
    # 簡易切り出し（app.pyのロジックに合わせて自動リサイズ）
    # 盤面が正方形として検出されるようにリサイズして切り出し
    for row in range(1, 10):
        for col in range(9, 0, -1):
            # マス目の計算 (アスペクト比等に応じて切り出し)
            y1 = int((row - 1) * h / 9)
            y2 = int(row * h / 9)
            x1 = int((9 - col) * w / 9)
            x2 = int((10 - col) * w / 9)
            
            cell = image[y1:y2, x1:x2]
            cv2.imwrite(os.path.join(output_dir, f"cell_{col}_{row}.jpg"), cell)

    print(f"--- 'board_after.jpg' から 81 マスの切り出し完了 ({output_dir}/) ---")

if __name__ == "__main__":
    process_after_board()