import cv2
import numpy as np
from PIL import Image, ImageOps

img_path = "board_after.jpg"
if not Image:
    print("画像が見つかりません")

pil_img = Image.open(img_path)
pil_img = ImageOps.exif_transpose(pil_img).convert('RGB')
img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

h, w = img.shape[:2]

# 100ピクセル単位で赤い目盛り線と数値を描画
grid_img = img.copy()
for x in range(0, w, 100):
    cv2.line(grid_img, (x, 0), (x, h), (0, 0, 255), 1)
    cv2.putText(grid_img, str(x), (x + 5, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

for y in range(0, h, 100):
    cv2.line(grid_img, (0, y), (w, y), (0, 0, 255), 1)
    cv2.putText(grid_img, str(y), (10, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

cv2.imwrite("board_with_grid.jpg", grid_img)
print(f"=== 画像解像度: 横 {w}px × 縦 {h}px ===")
print("'board_with_grid.jpg' を出力しました。将棋盤の4つの角の (X, Y) 座標を読み取ってください。")