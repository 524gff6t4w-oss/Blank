import cv2
import os

def split_board_directly(image_path):
    img = cv2.imread(image_path)
    if img is None:
        print("画像が見つかりません。ファイル名を確認してください。")
        return

    # 保存用フォルダを作成
    os.makedirs("cells", exist_ok=True)

    h, w, _ = img.shape
    cell_h = h // 9
    cell_w = w // 9

    count = 0
    for row in range(9):
        for col in range(9):
            y1, y2 = row * cell_h, (row + 1) * cell_h
            x1, x2 = col * cell_w, (col + 1) * cell_w
            
            cell_img = img[y1:y2, x1:x2]
            
            # 将棋の筋（9〜1）と段（1〜9）で命名
            suji = 9 - col
            dan = row + 1
            filename = f"cells/cell_{suji}_{dan}.jpg"
            
            cv2.imwrite(filename, cell_img)
            count += 1

    print(f"全{count}マスの切り出しが完了しました！'cells' フォルダを確認してください。")

# 写真のファイル名を指定
split_board_directly("shogi-board.jpg")