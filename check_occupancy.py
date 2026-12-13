import cv2
import numpy as np
import os

def is_piece_present(cell_img, threshold=120):
    """
    マス画像の中央部分を解析し、駒が存在するか判定
    :param cell_img: 1マスの画像
    :param threshold: 駒とみなすエッジピクセル数の閾値
    :return: (bool: 駒ありならTrue, int: 検出エッジ量)
    """
    h, w = cell_img.shape[:2]

    # マスの外枠線を拾わないよう、中央領域（20%〜80%）のみをクロップ
    margin_y = int(h * 0.2)
    margin_x = int(w * 0.2)
    center_crop = cell_img[margin_y:h-margin_y, margin_x:w-margin_x]

    # グレースケール化とぼかし処理
    gray = cv2.cvtColor(center_crop, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (3, 3), 0)

    # 駒の文字や輪郭のエッジ（輪郭線）を検出
    edges = cv2.Canny(blurred, 40, 120)
    edge_count = np.count_nonzero(edges)

    return edge_count > threshold, edge_count

def main():
    cells_dir = "cells"
    if not os.path.exists(cells_dir):
        print("エラー: 'cells/' ディレクトリが見つかりません。先に app.py を実行してください。")
        return

    # 盤面（9x9）の判定結果格納用
    board_status = np.zeros((9, 9), dtype=int)

    print("--- 駒有無判定結果 ---")
    for row in range(1, 10):
        row_str = ""
        for col in range(9, 0, -1):
            filename = f"cell_{col}_{row}.jpg"
            filepath = os.path.join(cells_dir, filename)

            if not os.path.exists(filepath):
                row_str += "? "
                continue

            cell_img = cv2.imread(filepath)
            has_piece, count = is_piece_present(cell_img)

            # 1: 駒あり, 0: 空マス
            board_status[row-1, 9-col] = 1 if has_piece else 0
            row_str += "■ " if has_piece else "□ "

        print(f"{row}段目: {row_str}")

    # 可視化用の盤面合成画像を作成
    visualize_board(board_status)

def visualize_board(board_status):
    """判定結果を9x9の格子状画像（occupancy_result.jpg）として出力"""
    result_img = np.zeros((450, 450, 3), dtype=np.uint8)
    cell_size = 50

    for r in range(9):
        for c in range(9):
            x1, y1 = c * cell_size, r * cell_size
            x2, y2 = (c + 1) * cell_size, (r + 1) * cell_size

            # 駒ありなら緑、空マスなら灰色の塗りつぶし
            color = (0, 200, 0) if board_status[r, c] == 1 else (60, 60, 60)
            cv2.rectangle(result_img, (x1, y1), (x2, y2), color, -1)
            cv2.rectangle(result_img, (x1, y1), (x2, y2), (255, 255, 255), 1)

            # マス目の文字描画
            label = "P" if board_status[r, c] == 1 else "."
            cv2.putText(result_img, label, (x1 + 18, y1 + 32),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

    cv2.imwrite("occupancy_result.jpg", result_img)
    print("\n・判定可視化画像: 'occupancy_result.jpg' を出力しました。")

if __name__ == "__main__":
    main()