import os
import cv2
import numpy as np
from PIL import Image, ImageOps

# 必要なら回転角度を調整（0, 90, 180, 270）
ROTATE_DEGREE = 90

def order_points(pts):
    """4つの座標を [左上, 右上, 右下, 左下] の順に並べ替える"""
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]    # 左上（x+yが最小）
    rect[2] = pts[np.argmax(s)]    # 右下（x+yが最大）

    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)] # 右上（y-xが最小）
    rect[3] = pts[np.argmax(diff)] # 左下（y-xが最大）
    return rect

def get_four_corners(contour):
    """輪郭から4隅の座標を取得する"""
    peri = cv2.arcLength(contour, True)
    for eps in [0.02, 0.03, 0.04, 0.05, 0.06]:
        approx = cv2.approxPolyDP(contour, eps * peri, True)
        if len(approx) == 4:
            return approx.reshape(4, 2).astype("float32")
    rect = cv2.minAreaRect(contour)
    return cv2.boxPoints(rect).astype("float32")

def detect_and_warp_board(img_path, prefix):
    if not os.path.exists(img_path):
        print(f"スキップ: '{img_path}' が見つかりません。")
        return False

    # Exifの向きを補正して読み込み
    pil_img = Image.open(img_path)
    pil_img = ImageOps.exif_transpose(pil_img).convert('RGB')
    orig_img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    orig_h, orig_w = orig_img.shape[:2]

    # 長辺800pxにリサイズして処理を統一
    target_size = 800.0
    scale = target_size / max(orig_h, orig_w)
    resized = cv2.resize(orig_img, (int(orig_w * scale), int(orig_h * scale)))

    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    # 1. 明るい木目領域を抽出し、外周のフチ（駒台の外枠など）を少し削る
    _, wood_thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    wood_inner = cv2.erode(wood_thresh, np.ones((11, 11), np.uint8), iterations=1)

    # 2. 木目の内側にある「黒い線（マス目の格子線）」だけを抽出
    dark_lines = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 15, 7
    )
    grid_only = cv2.bitwise_and(dark_lines, wood_inner)

    # 3. 短い線（駒の文字やゴミ）を除外し、盤を横断する長い直線だけを検出
    lines = cv2.HoughLinesP(
        grid_only, rho=1, theta=np.pi / 180, threshold=60, minLineLength=180, maxLineGap=25
    )

    if lines is None or len(lines) == 0:
        print(f"NG: '{img_path}' からマス目の直線を検出できませんでした。")
        return False

    # 検出した直線だけを描画し、格子全体を1つの四角い塊に結合
    grid_canvas = np.zeros_like(gray)
    for line in lines:
        x1, y1, x2, y2 = line.flatten()[:4]
        cv2.line(grid_canvas, (int(x1), int(y1)), (int(x2), int(y2)), 255, 4)

    grid_solid = cv2.morphologyEx(grid_canvas, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))

    # 4. 結合したマス目領域の4隅を取得
    contours, _ = cv2.findContours(grid_solid, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        print(f"NG: '{img_path}' の盤面領域が見つかりませんでした。")
        return False

    largest_cnt = max(contours, key=cv2.contourArea)
    corners_small = get_four_corners(largest_cnt)

    orig_pts = corners_small / scale
    ordered_pts = order_points(orig_pts)

    # 確認用画像を保存
    vis_img = orig_img.copy()
    cv2.drawContours(vis_img, [ordered_pts.astype(int)], -1, (0, 255, 0), max(5, int(orig_w / 200)))
    for pt in ordered_pts:
        cv2.circle(vis_img, tuple(pt.astype(int)), max(10, int(orig_w / 100)), (0, 0, 255), -1)
    cv2.imwrite(f"auto_detect_{prefix}.jpg", vis_img)

    # 450x450の正方形に射影変換
    dst = np.array([[0, 0], [449, 0], [449, 449], [0, 449]], dtype="float32")
    M = cv2.getPerspectiveTransform(ordered_pts, dst)
    warped = cv2.warpPerspective(orig_img, M, (450, 450))

    if ROTATE_DEGREE == 90:
        warped = cv2.rotate(warped, cv2.ROTATE_90_CLOCKWISE)
    elif ROTATE_DEGREE == 180:
        warped = cv2.rotate(warped, cv2.ROTATE_180)
    elif ROTATE_DEGREE == 270:
        warped = cv2.rotate(warped, cv2.ROTATE_90_COUNTERCLOCKWISE)

    cv2.imwrite(f"auto_warped_{prefix}.jpg", warped)
    print(f"OK: '{img_path}' の9x9マス目自動切り出し成功！ -> 'auto_warped_{prefix}.jpg'")
    return True

def main():
    print("--- 9x9マス目ベースの自動切り出しテスト ---")
    detect_and_warp_board("shogi-board.jpg", "before")
    detect_and_warp_board("board_after.jpg", "after")

if __name__ == "__main__":
    main()