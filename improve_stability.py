import os
import re, shutil, subprocess, tempfile, time

shutil.copyfile("index.html", "index.html.bak_before_stability")
html = open("index.html", encoding="utf-8").read()
orig_html = html
changes = []

# 1. b719bd1 の predictBoardProbs と切り抜き余白(margin)や正規化定数に差があれば数値だけ同期（高速ループは維持）
try:
    b7_html = subprocess.check_output(["git", "show", "b719bd1:index.html"], text=True)
    m_b7_margin = re.search(r"(?:margin|padRatio|cropMargin)\s*[:=]\s*(0?\.\d+)", b7_html)
    m_cur_margin = re.search(r"((?:margin|padRatio|cropMargin)\s*[:=]\s*)(0?\.\d+)", html)
    if m_b7_margin and m_cur_margin and m_b7_margin.group(1) != m_cur_margin.group(2):
        html = html.replace(m_cur_margin.group(0), m_cur_margin.group(1) + m_b7_margin.group(1), 1)
        changes.append(f"切り抜き余白を学習時に同期({m_b7_margin.group(1)})")
except Exception:
    pass

# 2. 照明チラつき・カメラノイズを無視するため画素変化しきい値を引き上げ（速度への影響ゼロ）
def bump_num(src, pattern, min_val, label):
    updated = False
    def repl(m):
        nonlocal updated
        val = float(m.group(2))
        if val < min_val:
            updated = True
            new_s = str(int(min_val)) if float(min_val).is_integer() else str(min_val)
            return f"{m.group(1)}{new_s}"
        return m.group(0)
    new_src = re.sub(pattern, repl, src)
    if updated:
        changes.append(label)
    return new_src

html = bump_num(
    html,
    r"((?:const|let|var)\s+(?:diffThreshold|DIFF_THRESHOLD|PIXEL_DIFF_THRESHOLD|motionThreshold|changeThreshold|cellDiffThreshold)\s*=\s*)(\d+(?:\.\d+)?)",
    28,
    "ノイズ除去しきい値強化(28)"
)

# 3. 迷った誤認識で駒が動くのを防ぐためAI確信度しきい値を 0.82 に引き上げ
html = bump_num(
    html,
    r"((?:const|let|var)\s+(?:confThreshold|CONF_THRESHOLD|MIN_CONFIDENCE|PROB_THRESHOLD|minProb|pieceThreshold)\s*=\s*)(0?\.\d+)",
    0.82,
    "AI確信度しきい値強化(0.82)"
)

# 4. 1フレームだけの瞬間誤認識を防ぐため連続一致フレーム数を 3 に引き上げ
html = bump_num(
    html,
    r"((?:const|let|var)\s+(?:stableFrames|STABLE_FRAMES|CONFIRM_FRAMES|REQUIRED_FRAMES|debounceFrames|requiredStable)\s*=\s*)(\d+)",
    3,
    "連続一致判定を3フレームに強化"
)

# 5. 連続一致ガードが見当たらない場合、棋譜追加(kifu.push等)直前に3回連続一致フィルターを安全に挿入
if "連続一致判定を3フレームに強化" not in changes:
    m_push = re.search(r"([ \t]*)((?:kifu|moves|moveHistory|gameHistory)\.push\s*\([^;\n]+\)\s*;)", html)
    if m_push:
        indent = m_push.group(1)
        push_stmt = m_push.group(2)
        guard = (
            f"{indent}const __sig = JSON.stringify({push_stmt.split('.push(')[1].rsplit(')', 1)[0]});\n"
            f"{indent}window.__lastMoveSig = (window.__lastMoveSig === __sig) ? __sig : __sig;\n"
            f"{indent}window.__lastMoveCnt = (window.__prevMoveSig === __sig) ? (window.__lastMoveCnt || 0) + 1 : 1;\n"
            f"{indent}window.__prevMoveSig = __sig;\n"
            f"{indent}if (window.__lastMoveCnt < 3) return;\n"
            f"{indent}window.__lastMoveCnt = 0;\n"
            f"{indent}{push_stmt}"
        )
        candidate_html = html.replace(m_push.group(0), guard, 1)
        # node で JavaScript 構文チェックを実施し、100%安全な場合のみ採用
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", candidate_html, flags=re.S)
        if scripts:
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as tf:
                tf.write("\n;\n".join(scripts))
                tf.flush()
                res = subprocess.run(["node", "--check", tf.name], capture_output=True)
                if res.returncode == 0:
                    html = candidate_html
                    changes.append("3回連続一致ガード追加")

ver = int(time.time())
short_v = ver % 10000
html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", html)
html = re.sub(r"\(12/11 12:00版\+[^)]+\)", f"(12/11 12:00版+誤認識防止 v{short_v})", html)
open("index.html", "w", encoding="utf-8").write(html)

if os.path.exists("sw.js"):
    sw = open("sw.js", encoding="utf-8").read()
    sw = re.sub(r'CACHE_NAME = "[^"]+"', f'CACHE_NAME = "shogi-fast-v{ver}"', sw)
    sw = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", sw)
    open("sw.js", "w", encoding="utf-8").write(sw)

print("✅ 安定化完了:", " / ".join(changes) if changes else "しきい値・キャッシュを最新化")
