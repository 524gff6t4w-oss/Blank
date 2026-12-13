import os
import sys
import json
import shutil
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
from torchvision import transforms, models
from PIL import Image

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except ImportError:
    pass

# =========================================================
# 【設定】
ROTATE_DEGREE = 0
BASE_MODEL_PATH = "base_shogi_model.pth"
MODEL_PATH = "shogi_model.pth"
STATE_FILE = "game_state.json"
LAST_WARPED_IMG = "last_board_warped.jpg"
KIFU_TEXT_FILE = "kifu.txt"
# =========================================================

PIECE_NAMES = {
    "pawn": "歩", "lance": "香", "knight": "桂", "silver": "銀",
    "gold": "金", "bishop": "角", "rook": "飛", "king": "玉",
    "empty": " ・ "
}

PROMOTED_NAMES = {
    "pawn": "と", "lance": "杏", "knight": "圭", "silver": "全",
    "bishop": "馬", "rook": "龍"
}

SFEN_PIECE_MAP = {
    "pawn": "p", "lance": "l", "knight": "n", "silver": "s",
    "gold": "g", "bishop": "b", "rook": "r", "king": "k"
}

KANJI_NUMS = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六", 7: "七", 8: "八", 9: "九"}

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

def build_initial_board():
    board = []
    for r_idx in range(9):
        row_cells = []
        for c_idx in range(9):
            p = INITIAL_LAYOUT[r_idx][c_idx]
            if p == "empty":
                row_cells.append({"owner": None, "piece": None, "promoted": False})
            else:
                owner = "gote" if r_idx <= 2 else "sente"
                row_cells.append({"owner": owner, "piece": p, "promoted": False})
        board.append(row_cells)
    return board

# =========================================================
# 1. ResNet18 AIモデル読み込み・推論・開始局面キャリブレーション
# =========================================================
val_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
])

calib_aug_transform = transforms.Compose([
    transforms.Resize((128, 128)),
    transforms.RandomRotation(degrees=2),
    transforms.ColorJitter(brightness=0.25, contrast=0.25, saturation=0.15),
    transforms.RandomAffine(degrees=0, translate=(0.02, 0.02), scale=(0.98, 1.02)),
])

def crop_cell_with_margin(warped_img, r_idx, c_idx, pad=6):
    cell_size = 900 // 9
    y1 = max(0, r_idx * cell_size - pad)
    y2 = min(900, (r_idx + 1) * cell_size + pad)
    x1 = max(0, c_idx * cell_size - pad)
    x2 = min(900, (c_idx + 1) * cell_size + pad)
    return warped_img[y1:y2, x1:x2]

def load_ai_model(model_path=MODEL_PATH):
    if not os.path.exists(model_path):
        print(f"エラー: '{model_path}' が見つかりません。")
        return None, None, None
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    checkpoint = torch.load(model_path, map_location=device)
    classes = checkpoint["classes"]

    model = models.resnet18(weights=None)
    model.fc = nn.Linear(model.fc.in_features, len(classes))
    model.load_state_dict(checkpoint["model_state_dict"])
    model = model.to(device)
    model.eval()
    return model, classes, device

def calibrate_model_with_initial_board(warped_img, epochs=6):
    if not os.path.exists(BASE_MODEL_PATH):
        if os.path.exists(MODEL_PATH):
            shutil.copy2(MODEL_PATH, BASE_MODEL_PATH)
        else:
            print(f"エラー: ベースモデル '{MODEL_PATH}' が見つかりません。")
            return False

    model, classes, device = load_ai_model(BASE_MODEL_PATH)
    if model is None:
        return False

    class_to_idx = {c: i for i, c in enumerate(classes)}
    tensors = []
    labels = []

    for r_idx in range(9):
        for c_idx in range(9):
            label_name = INITIAL_LAYOUT[r_idx][c_idx]
            if label_name not in class_to_idx:
                continue
            label_idx = class_to_idx[label_name]

            cell_bgr = crop_cell_with_margin(warped_img, r_idx, c_idx, pad=6)
            cell_rgb = cv2.cvtColor(cell_bgr, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(cell_rgb)

            tensors.append(val_transform(pil_img))
            labels.append(label_idx)
            tensors.append(val_transform(pil_img))
            labels.append(label_idx)

            for _ in range(14):
                aug_pil = calib_aug_transform(pil_img)
                tensors.append(val_transform(aug_pil))
                labels.append(label_idx)

    dataset = TensorDataset(torch.stack(tensors), torch.tensor(labels, dtype=torch.long))
    loader = DataLoader(dataset, batch_size=32, shuffle=True)

    criterion = nn.CrossEntropyLoss()
    optimizer = optim.Adam(model.parameters(), lr=0.0002)

    print(f"開始局面の写真から現在の照明・カメラ環境を学習中（全{epochs}周）...")
    model.train()
    for ep in range(1, epochs + 1):
        correct = 0
        total = 0
        for bx, by in loader:
            bx, by = bx.to(device), by.to(device)
            optimizer.zero_grad()
            out = model(bx)
            loss = criterion(out, by)
            loss.backward()
            optimizer.step()

            preds = out.argmax(dim=1)
            correct += (preds == by).sum().item()
            total += by.size(0)
        print(f"  [{ep}/{epochs}周目] 盤面適合度: {correct / total * 100:.1f}%")

    model.eval()
    torch.save({
        "model_state_dict": model.state_dict(),
        "classes": classes
    }, MODEL_PATH)
    print("環境キャリブレーション完了！AIモデルを更新しました。")
    return True

def predict_board_probs(warped_img, model, classes, device):
    coords = []
    tensors = []

    for row in range(1, 10):
        for col in range(9, 0, -1):
            r_idx = row - 1
            c_idx = 9 - col
            cell_bgr = crop_cell_with_margin(warped_img, r_idx, c_idx, pad=6)
            cell_rgb = cv2.cvtColor(cell_bgr, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(cell_rgb)
            tensors.append(val_transform(pil_img))
            coords.append((col, row))

    batch_tensor = torch.stack(tensors).to(device)
    with torch.no_grad():
        outputs = model(batch_tensor)
        probs_batch = torch.softmax(outputs, dim=1).cpu().numpy()

    state_probs = {}
    for idx, (col, row) in enumerate(coords):
        probs = probs_batch[idx]
        pred_idx = int(np.argmax(probs))
        pred_cls = classes[pred_idx]
        prob_dict = {classes[i]: float(probs[i]) for i in range(len(classes))}
        state_probs[(col, row)] = (pred_cls, prob_dict)

    return state_probs

def compute_cell_change_metrics(warped_before, warped_after):
    """
    各マスについて:
    1) diff_scores: 輝度変化スコア (0.0〜1.0)
    2) vanish_scores: 位置ズレを許容した相関低下度 (駒が本当に消えたか: 0.0〜1.0)
    を返す。
    """
    if warped_before is None or warped_after is None:
        default = {(c, r): 0.5 for r in range(1, 10) for c in range(1, 10)}
        return default, default

    g_bef = cv2.cvtColor(cv2.resize(warped_before, (900, 900)), cv2.COLOR_BGR2GRAY).astype(np.float32)
    g_aft = cv2.cvtColor(cv2.resize(warped_after, (900, 900)), cv2.COLOR_BGR2GRAY).astype(np.float32)

    g_aft = (g_aft - np.mean(g_aft)) * (np.std(g_bef) / (np.std(g_aft) + 1e-6)) + np.mean(g_bef)
    diff_map = np.abs(g_bef - g_aft)

    raw_diffs = {}
    raw_vanish = {}

    for row in range(1, 10):
        for col in range(9, 0, -1):
            r_idx = row - 1
            c_idx = 9 - col

            # 1) マス内側（18px〜82px）の上位40%ピクセル平均差分で外枠ズレの影響を軽減
            y1, y2 = r_idx * 100 + 18, (r_idx + 1) * 100 - 18
            x1, x2 = c_idx * 100 + 18, (c_idx + 1) * 100 - 18
            patch = diff_map[y1:y2, x1:x2]
            raw_diffs[(col, row)] = float(np.mean(np.sort(patch.flatten())[-int(patch.size * 0.40):]))

            # 2) 数ピクセルの位置ズレを許容して「同じ駒がまだ残っているか」を照合
            ty1, ty2 = r_idx * 100 + 22, (r_idx + 1) * 100 - 22
            tx1, tx2 = c_idx * 100 + 22, (c_idx + 1) * 100 - 22
            tpl = g_aft[ty1:ty2, tx1:tx2]

            sy1 = max(0, r_idx * 100 + 10)
            sy2 = min(900, (r_idx + 1) * 100 - 10)
            sx1 = max(0, c_idx * 100 + 10)
            sx2 = min(900, (c_idx + 1) * 100 - 10)
            search = g_bef[sy1:sy2, sx1:sx2]

            if search.shape[0] >= tpl.shape[0] and search.shape[1] >= tpl.shape[1]:
                res = cv2.matchTemplate(search, tpl, cv2.TM_CCOEFF_NORMED)
                max_corr = float(np.max(res))
            else:
                max_corr = 0.5
            raw_vanish[(col, row)] = float(np.clip(1.0 - max_corr, 0.0, 1.5))

    def normalize_dict(d, min_denom=10.0):
        vals = np.array(list(d.values()))
        max_v = float(np.max(vals))
        med_v = float(np.median(vals))
        denom = max(max_v - med_v, min_denom)
        return {k: float(np.clip((v - med_v) / denom, 0.0, 1.0)) for k, v in d.items()}

    return normalize_dict(raw_diffs, 10.0), normalize_dict(raw_vanish, 0.15)

# =========================================================
# 2. 盤面の4隅自動検出 ＋ 木のフチ（余白）トリミング
# =========================================================
def read_image_bgr(img_path):
    orig_img = cv2.imread(img_path)
    if orig_img is not None:
        return orig_img
    try:
        pil_img = Image.open(img_path).convert("RGB")
        return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
    except Exception:
        return None

def line_intersection(line1, line2):
    vx1, vy1, x1, y1 = line1
    vx2, vy2, x2, y2 = line2
    det = vx2 * vy1 - vx1 * vy2
    if abs(det) < 1e-6:
        return None
    t = ((y2 - y1) * vx2 - (x2 - x1) * vy2) / det
    return np.array([x1 + t * vx1, y1 + t * vy1], dtype="float32")

def fit_longest_straight_line(points, threshold=2.0):
    n = len(points)
    if n < 10:
        return None
    best_inliers = []
    step = max(1, n // 70)
    for i in range(0, n, step):
        for j in range(i + step, n, step):
            p1, p2 = points[i], points[j]
            vec = p2 - p1
            length = np.linalg.norm(vec)
            if length < 20.0:
                continue
            vx, vy = vec[0] / length, vec[1] / length
            dists = np.abs((points[:, 0] - p1[0]) * vy - (points[:, 1] - p1[1]) * vx)
            inliers = points[dists < threshold]
            if len(inliers) > len(best_inliers):
                best_inliers = inliers

    if len(best_inliers) < 10:
        raw = cv2.fitLine(points, cv2.DIST_L1, 0, 0.01, 0.01).flatten()
        return (float(raw[0]), float(raw[1]), float(raw[2]), float(raw[3]))

    fine = cv2.fitLine(best_inliers, cv2.DIST_L2, 0, 0.01, 0.01).flatten()
    return (float(fine[0]), float(fine[1]), float(fine[2]), float(fine[3]))

def fit_true_board_corners(contour):
    pts = contour.reshape(-1, 2).astype("float32")
    n = len(pts)
    cx, cy = np.median(pts, axis=0)
    top_pts, bottom_pts, left_pts, right_pts = [], [], [], []

    for i in range(n):
        p_prev = pts[(i - 5) % n]
        p_next = pts[(i + 5) % n]
        dx = abs(p_next[0] - p_prev[0])
        dy = abs(p_next[1] - p_prev[1])
        p = pts[i]

        if dx > dy * 1.5:
            if p[1] < cy:
                top_pts.append(p)
            else:
                bottom_pts.append(p)
        elif dy > dx * 1.5:
            if p[0] < cx:
                left_pts.append(p)
            else:
                right_pts.append(p)

    if len(top_pts) > 20:
        top_arr = np.array(top_pts, dtype="float32")
        med_y = np.median(top_arr[:, 1])
        top_arr = top_arr[np.abs(top_arr[:, 1] - med_y) < 25.0]
        if len(top_arr) >= 10:
            top_pts = top_arr.tolist()

    top_line = fit_longest_straight_line(np.array(top_pts, dtype="float32"))
    bottom_line = fit_longest_straight_line(np.array(bottom_pts, dtype="float32"))
    left_line = fit_longest_straight_line(np.array(left_pts, dtype="float32"))
    right_line = fit_longest_straight_line(np.array(right_pts, dtype="float32"))

    if any(l is None for l in [top_line, bottom_line, left_line, right_line]):
        return cv2.boxPoints(cv2.minAreaRect(contour)).astype("float32")

    tl = line_intersection(top_line, left_line)
    tr = line_intersection(top_line, right_line)
    br = line_intersection(bottom_line, right_line)
    bl = line_intersection(bottom_line, left_line)

    if any(pt is None for pt in [tl, tr, br, bl]):
        return cv2.boxPoints(cv2.minAreaRect(contour)).astype("float32")

    return np.array([tl, tr, br, bl], dtype="float32")

def trim_wood_margin_to_grid(full_warped):
    gray = cv2.cvtColor(full_warped, cv2.COLOR_BGR2GRAY)
    bh_v = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, np.ones((1, 13), np.uint8))
    bh_h = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, np.ones((13, 1), np.uint8))

    v_prof = np.percentile(bh_v[150:850, :], 35, axis=0)
    h_prof = np.percentile(bh_h[:, 150:850], 35, axis=1)

    def best_margin_span(prof):
        n = len(prof)
        best_sc = -1e9
        best_sp = (35, 965)
        for s in range(10, 85):
            for e in range(915, 991):
                positions = np.linspace(s, e, 10)
                sc = 0.0
                for pos in positions:
                    idx = int(round(pos))
                    sc += float(np.max(prof[max(0, idx - 2):min(n, idx + 3)]))
                if sc > best_sc:
                    best_sc = sc
                    best_sp = (s, e)
        return best_sp

    x0, x1 = best_margin_span(v_prof)
    y0, y1 = best_margin_span(h_prof)
    return full_warped[y0:y1, x0:x1]

def rotate_image(img, deg):
    if deg == 90:
        return cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    elif deg == 180:
        return cv2.rotate(img, cv2.ROTATE_180)
    elif deg == 270:
        return cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    return img

def align_with_reference(warped, ref_path):
    if not ref_path or not os.path.exists(ref_path):
        return warped
    ref = cv2.imread(ref_path)
    if ref is None:
        return warped
    g_ref = np.float32(cv2.cvtColor(cv2.resize(ref, (900, 900)), cv2.COLOR_BGR2GRAY))
    g_tgt = np.float32(cv2.cvtColor(warped, cv2.COLOR_BGR2GRAY))
    (dx, dy), _ = cv2.phaseCorrelate(g_ref, g_tgt)
    if abs(dx) <= 25 and abs(dy) <= 25:
        M = np.float32([[1, 0, -dx], [0, 1, -dy]])
        warped = cv2.warpAffine(warped, M, (900, 900))
    return warped

def save_grid_debug_image(warped, out_path="grid_check.jpg"):
    vis = warped.copy()
    step = 100
    for i in range(1, 9):
        cv2.line(vis, (i * step, 0), (i * step, 900), (0, 0, 255), 2)
        cv2.line(vis, (0, i * step), (900, i * step), (0, 0, 255), 2)
    cv2.imwrite(out_path, vis)

def auto_warp_board(img_path, ref_path=None):
    orig_img = read_image_bgr(img_path)
    if orig_img is None:
        return None
    orig_h, orig_w = orig_img.shape[:2]

    target_size = 800.0
    scale = target_size / max(orig_h, orig_w)
    resized = cv2.resize(orig_img, (int(orig_w * scale), int(orig_h * scale)))

    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    _, wood_thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    wood_clean = cv2.morphologyEx(wood_thresh, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    wood_clean = cv2.morphologyEx(wood_clean, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))

    contours, _ = cv2.findContours(wood_clean, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return None

    largest_cnt = max(contours, key=cv2.contourArea)
    corners_small = fit_true_board_corners(largest_cnt)
    ordered_pts = corners_small / scale

    dst = np.array([[0, 0], [1000, 0], [1000, 1000], [0, 1000]], dtype="float32")
    M = cv2.getPerspectiveTransform(ordered_pts, dst)
    full_warped = cv2.warpPerspective(orig_img, M, (1000, 1000))

    grid_cropped = trim_wood_margin_to_grid(full_warped)
    warped = cv2.resize(grid_cropped, (900, 900))
    warped = rotate_image(warped, ROTATE_DEGREE)
    warped = align_with_reference(warped, ref_path)
    save_grid_debug_image(warped, "grid_check.jpg")
    return warped

# =========================================================
# 3. 将棋ルール判定
# =========================================================
def is_path_clear(board, from_pos, to_pos):
    fc, fr = from_pos
    tc, tr = to_pos
    dc = 0 if tc == fc else (1 if tc > fc else -1)
    dr = 0 if tr == fr else (1 if tr > fr else -1)
    c, r = fc + dc, fr + dr
    while (c, r) != (tc, tr):
        if board[r - 1][9 - c]["owner"] is not None:
            return False
        c += dc
        r += dr
    return True

def is_legal_move(board, piece, promoted, from_pos, to_pos, is_sente):
    fc, fr = from_pos
    tc, tr = to_pos
    if fc == tc and fr == tr:
        return False

    target_cell = board[tr - 1][9 - tc]
    if target_cell["owner"] == ("sente" if is_sente else "gote"):
        return False

    fwd = -1 if is_sente else 1
    r_row = (tr - fr) * fwd
    r_col = abs(tc - fc)

    effective_piece = "gold" if (promoted and piece in ["pawn", "lance", "knight", "silver"]) else piece

    if effective_piece == "pawn":
        return r_col == 0 and r_row == 1
    elif effective_piece == "lance":
        return r_col == 0 and r_row > 0 and is_path_clear(board, from_pos, to_pos)
    elif effective_piece == "knight":
        return r_col == 1 and r_row == 2
    elif effective_piece == "silver":
        return (r_row == 1 and r_col <= 1) or (r_row == -1 and r_col == 1)
    elif effective_piece == "gold":
        return (r_row == 1 and r_col <= 1) or (r_row == 0 and r_col == 1) or (r_row == -1 and r_col == 0)
    elif effective_piece == "king":
        return abs(tc - fc) <= 1 and abs(tr - fr) <= 1
    elif effective_piece == "rook":
        if promoted and abs(tc - fc) <= 1 and abs(tr - fr) <= 1:
            return True
        return ((tc == fc and tr != fr) or (tr == fr and tc != fc)) and is_path_clear(board, from_pos, to_pos)
    elif effective_piece == "bishop":
        if promoted and abs(tc - fc) <= 1 and abs(tr - fr) <= 1:
            return True
        return (abs(tc - fc) == abs(tr - fr) and tc != fc) and is_path_clear(board, from_pos, to_pos)
    return False

def can_promote(piece, promoted, from_row, to_row, is_sente):
    if promoted or piece in ["gold", "king"]:
        return False, False
    in_zone = (from_row <= 3 or to_row <= 3) if is_sente else (from_row >= 7 or to_row >= 7)
    if not in_zone:
        return False, False
    must = False
    if piece in ["pawn", "lance"] and ((is_sente and to_row == 1) or (not is_sente and to_row == 9)):
        must = True
    if piece == "knight" and ((is_sente and to_row <= 2) or (not is_sente and to_row >= 8)):
        must = True
    return True, must

def generate_sfen(board, hands, turn_sente, move_num):
    sfen_rows = []
    for r_idx in range(9):
        sfen_row = ""
        empty_count = 0
        for c_idx in range(9):
            cell = board[r_idx][c_idx]
            if cell["owner"] is None:
                empty_count += 1
            else:
                if empty_count > 0:
                    sfen_row += str(empty_count)
                    empty_count = 0
                ch = SFEN_PIECE_MAP[cell["piece"]]
                ch = ch.upper() if cell["owner"] == "sente" else ch.lower()
                if cell["promoted"]:
                    ch = "+" + ch
                sfen_row += ch
        if empty_count > 0:
            sfen_row += str(empty_count)
        sfen_rows.append(sfen_row)

    hand_order = ["rook", "bishop", "gold", "silver", "knight", "lance", "pawn"]
    hand_str = ""
    for owner, is_upper in [("sente", True), ("gote", False)]:
        for p in hand_order:
            cnt = hands[owner].count(p)
            if cnt > 0:
                ch = SFEN_PIECE_MAP[p].upper() if is_upper else SFEN_PIECE_MAP[p].lower()
                hand_str += (str(cnt) if cnt > 1 else "") + ch
    if not hand_str:
        hand_str = "-"

    turn_char = "b" if turn_sente else "w"
    return f"{'/'.join(sfen_rows)} {turn_char} {hand_str} {move_num + 1}"

def print_board_state(state):
    board = state["board"]
    print("\n================ 現在の対局盤面 ================")
    print(f"後手持ち駒: {[PIECE_NAMES[p] for p in state['hands']['gote']] or 'なし'}")
    print("  9   8   7   6   5   4   3   2   1")
    for r_idx in range(9):
        row_str = ""
        for c_idx in range(9):
            cell = board[r_idx][c_idx]
            if cell["owner"] is None:
                row_str += "  ・ "
            else:
                mark = "▲" if cell["owner"] == "sente" else "△"
                name = PROMOTED_NAMES[cell["piece"]] if cell["promoted"] else PIECE_NAMES[cell["piece"]]
                row_str += f" {mark}{name}"
        print(f"{row_str}  | {r_idx + 1}")
    print(f"先手持ち駒: {[PIECE_NAMES[p] for p in state['hands']['sente']] or 'なし'}")
    print("================================================")

# =========================================================
# 4. 対局初期化（init）＆ 1手記録（move）
# =========================================================
def init_game(img_path=None, skip_train=False):
    if os.path.exists(LAST_WARPED_IMG):
        os.remove(LAST_WARPED_IMG)

    if img_path:
        if not os.path.exists(img_path):
            print(f"エラー: 画像 '{img_path}' が見つかりません。")
            return
        warped = auto_warp_board(img_path, ref_path=None)
        if warped is None:
            print("エラー: 初期盤面の画像から将棋盤を検出できませんでした。")
            return
        cv2.imwrite(LAST_WARPED_IMG, warped)

        if not skip_train:
            calibrate_model_with_initial_board(warped, epochs=6)

    board = build_initial_board()
    state = {
        "move_count": 0,
        "turn": "sente",
        "board": board,
        "hands": {"sente": [], "gote": []},
        "kifu": []
    }

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    with open(KIFU_TEXT_FILE, "w", encoding="utf-8") as f:
        f.write("=== 自動記録棋譜 ===\n")

    print("対局を初期配置から開始しました！")
    print_board_state(state)

def record_next_move(next_img_path):
    if not os.path.exists(STATE_FILE):
        print("エラー: 先に `python record_move.py init 開始写真.jpg` で対局を開始してください。")
        return
    if not os.path.exists(next_img_path):
        print(f"エラー: 画像 '{next_img_path}' が見つかりません。")
        return

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        state = json.load(f)

    model, classes, device = load_ai_model(MODEL_PATH)
    if model is None:
        return

    board = state["board"]
    ref_path = LAST_WARPED_IMG if os.path.exists(LAST_WARPED_IMG) else None
    warped_before = cv2.imread(ref_path) if ref_path else None
    warped_after = auto_warp_board(next_img_path, ref_path=ref_path)
    if warped_after is None:
        print("エラー: 新しい画像から盤面を検出できませんでした。")
        return

    probs_before = predict_board_probs(warped_before, model, classes, device) if warped_before is not None else None
    probs_after = predict_board_probs(warped_after, model, classes, device)
    diff_scores, vanish_scores = compute_cell_change_metrics(warped_before, warped_after)

    turn = state["turn"]
    is_sente = (turn == "sente")
    mark = "▲" if is_sente else "△"
    candidates = []

    # A. 盤上の駒の移動候補を評価
    for fr in range(1, 10):
        for fc in range(1, 10):
            cell = board[fr - 1][9 - fc]
            if cell["owner"] != turn:
                continue

            piece = cell["piece"]
            promoted = cell["promoted"]
            cls_a, pa = probs_after[(fc, fr)]
            src_diff = diff_scores[(fc, fr)]
            src_vanish = vanish_scores[(fc, fr)]

            if probs_before is not None:
                _, pb = probs_before[(fc, fr)]
                ai_leave = (1.0 - pb["empty"]) * pa["empty"] * 1.4 + (1.0 if cls_a == "empty" else 0.0)
            else:
                ai_leave = pa["empty"] * 1.4 + (1.0 if cls_a == "empty" else 0.0)

            # 単純な輝度差分だけでなく、位置ズレ補正後の「駒が本当に消えた度合い(src_vanish)」を重視
            leave_score = ai_leave + src_diff * 1.2 + src_vanish * 1.8

            for tr in range(1, 10):
                for tc in range(1, 10):
                    if not is_legal_move(board, piece, promoted, (fc, fr), (tc, tr), is_sente):
                        continue

                    dest_cell = board[tr - 1][9 - tc]
                    dest_cls_a, dest_pa = probs_after[(tc, tr)]
                    dest_cls_b = probs_before[(tc, tr)][0] if probs_before is not None else None
                    dst_diff = diff_scores[(tc, tr)]

                    non_empty_mass = max(1.0 - dest_pa["empty"], 1e-3)
                    piece_share = dest_pa.get(piece, 0.0) / non_empty_mass if non_empty_mass > 0.01 else 0.0

                    can_prom, must_prom = can_promote(piece, promoted, fr, tr, is_sente)
                    prom_options = [True] if must_prom else ([False, True] if can_prom else [False])

                    for do_promote in prom_options:
                        arrive_score = (1.0 - dest_pa["empty"]) + dst_diff * 2.2
                        if do_promote:
                            non_orig_share = max(0.0, 1.0 - piece_share)
                            arrive_score += non_orig_share * 1.4
                        else:
                            arrive_score += piece_share * 1.6

                        if dest_cell["owner"] is None and dest_cls_a != "empty":
                            arrive_score += 0.8
                        elif dest_cell["owner"] is not None:
                            if dest_cls_b is not None and dest_cls_a != dest_cls_b:
                                arrive_score += 0.6
                            elif dest_cls_a != "empty":
                                arrive_score += 0.5

                        total_score = leave_score + arrive_score
                        candidates.append({
                            "score": total_score,
                            "type": "move",
                            "from": (fc, fr),
                            "to": (tc, tr),
                            "piece": piece,
                            "was_promoted": promoted,
                            "promote": do_promote
                        })

    # B. 持ち駒からの「打ち駒」候補を評価
    unique_hand = list(set(state["hands"][turn]))
    for drop_piece in unique_hand:
        for tr in range(1, 10):
            for tc in range(1, 10):
                if board[tr - 1][9 - tc]["owner"] is not None:
                    continue
                if drop_piece == "pawn":
                    has_pawn = any(
                        board[r][9 - tc]["owner"] == turn and board[r][9 - tc]["piece"] == "pawn" and not board[r][9 - tc]["promoted"]
                        for r in range(9)
                    )
                    if has_pawn:
                        continue
                if drop_piece in ["pawn", "lance"] and ((is_sente and tr == 1) or (not is_sente and tr == 9)):
                    continue
                if drop_piece == "knight" and ((is_sente and tr <= 2) or (not is_sente and tr >= 8)):
                    continue

                dest_cls_a, dest_pa = probs_after[(tc, tr)]
                dst_diff = diff_scores[(tc, tr)]
                if dest_cls_a == "empty" and dst_diff < 0.35:
                    continue

                non_empty_mass = max(1.0 - dest_pa["empty"], 1e-3)
                piece_share = dest_pa.get(drop_piece, 0.0) / non_empty_mass if non_empty_mass > 0.01 else 0.0
                drop_score = 1.5 + dst_diff * 2.8 + piece_share * 1.6 + (1.0 - dest_pa["empty"])
                candidates.append({
                    "score": drop_score,
                    "type": "drop",
                    "from": None,
                    "to": (tc, tr),
                    "piece": drop_piece,
                    "was_promoted": False,
                    "promote": False
                })

    if not candidates:
        print("エラー: ルールに適合する指し手が検出できませんでした。")
        return

    candidates.sort(key=lambda x: x["score"], reverse=True)
    best = candidates[0]

    tc, tr = best["to"]
    piece = best["piece"]
    p_kanji = PROMOTED_NAMES[piece] if best["was_promoted"] else PIECE_NAMES[piece]

    if best["type"] == "drop":
        move_jp = f"{mark}{tc}{KANJI_NUMS[tr]}{p_kanji}打"
        move_sfen = f"{SFEN_PIECE_MAP[piece].upper()}*{tc}{tr}"
        state["hands"][turn].remove(piece)
        board[tr - 1][9 - tc] = {"owner": turn, "piece": piece, "promoted": False}
    else:
        fc, fr = best["from"]
        prom_str = "成" if best["promote"] else ""
        move_jp = f"{mark}{tc}{KANJI_NUMS[tr]}{p_kanji}{prom_str}"
        move_sfen = f"{fc}{fr}{tc}{tr}{'+' if best['promote'] else ''}"

        captured = board[tr - 1][9 - tc]
        if captured["owner"] is not None:
            state["hands"][turn].append(captured["piece"])

        board[fr - 1][9 - fc] = {"owner": None, "piece": None, "promoted": False}
        board[tr - 1][9 - tc] = {
            "owner": turn,
            "piece": piece,
            "promoted": (best["was_promoted"] or best["promote"])
        }

    state["move_count"] += 1
    state["turn"] = "gote" if is_sente else "sente"
    record_line = f"{state['move_count']}手目: {move_jp} ({move_sfen})"
    state["kifu"].append(record_line)

    cv2.imwrite(LAST_WARPED_IMG, warped_after)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    with open(KIFU_TEXT_FILE, "a", encoding="utf-8") as f:
        f.write(record_line + "\n")

    print(f"\n=================== {state['move_count']}手目 検出完了 ===================")
    print(f"検出された指し手 : {move_jp}  (SFEN: {move_sfen})")
    print(f"次の手番         : {'先手 (▲)' if state['turn'] == 'sente' else '後手 (△)'}")
    print(f"現在の盤面SFEN   : {generate_sfen(board, state['hands'], state['turn'] == 'sente', state['move_count'])}")
    print("======================================================")
    print_board_state(state)

    print("\n--- これまでの棋譜 ---")
    for line in state["kifu"]:
        print(" ", line)

def main():
    if len(sys.argv) < 2:
        print("使い方:")
        print("  1. 対局開始（自動学習あり）: python record_move.py init 開始写真.jpg")
        print("  2. 対局開始（学習スキップ）: python record_move.py init 開始写真.jpg --no-train")
        print("  3. 次の手を記録            : python record_move.py move 1手目写真.jpg")
        print("  4. 現在の状況表示          : python record_move.py status")
        return

    cmd = sys.argv[1]
    if cmd == "init":
        img = None
        skip_train = ("--no-train" in sys.argv)
        for arg in sys.argv[2:]:
            if not arg.startswith("--"):
                img = arg
                break
        init_game(img, skip_train=skip_train)
    elif cmd == "move":
        if len(sys.argv) < 3:
            print("エラー: 画像ファイル名を指定してください")
            return
        record_next_move(sys.argv[2])
    elif cmd == "status":
        if not os.path.exists(STATE_FILE):
            print("対局データがありません。")
            return
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
        print_board_state(state)
        print("\n--- これまでの棋譜 ---")
        for line in state["kifu"]:
            print(" ", line)
    else:
        print(f"不明なコマンドです: {cmd}")

if __name__ == "__main__":
    main()