import os, re, shutil, subprocess, tempfile, time

shutil.copyfile("index.html", "index.html.bak_before_openingfix")
html = open("index.html", encoding="utf-8").read()
changes = []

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

# 1. 照明チラつき除去（処理速度はそのまま）
html = bump_num(
    html,
    r"((?:const|let|var)\s+(?:diffThreshold|DIFF_THRESHOLD|PIXEL_DIFF_THRESHOLD|motionThreshold|changeThreshold|cellDiffThreshold)\s*=\s*)(\d+(?:\.\d+)?)",
    32,
    "画素変化しきい値(32)"
)

# 2. AI確信度しきい値を 0.85 に強化
html = bump_num(
    html,
    r"((?:const|let|var)\s+(?:confThreshold|CONF_THRESHOLD|MIN_CONFIDENCE|PROB_THRESHOLD|minProb|pieceThreshold)\s*=\s*)(0?\.\d+)",
    0.85,
    "AI確信度しきい値(0.85)"
)

# 3. 連続一致フレーム数を 3 に設定（約0.6秒で確定＝序盤の早指しに対応）
html = re.sub(
    r"((?:const|let|var)\s+(?:stableFrames|STABLE_FRAMES|CONFIRM_FRAMES|REQUIRED_FRAMES|debounceFrames|requiredStable)\s*=\s*)\d+",
    r"\g<1>3",
    html
)

# 4. 「時間経過による強制確定（タイムアウト記録）」の定数・条件を無効化
force_patterns = [
    r"((?:const|let|var)\s+(?:FORCE_\w+|force\w*Timeout|MAX_WAIT\w*|maxWait\w*|COMMIT_TIMEOUT|commitTimeout|PENDING_TIMEOUT|pendingTimeout|STUCK_TIMEOUT|stuckTimeout)\s*=\s*)(\d+)",
]
for pat in force_patterns:
    new_html, n = re.subn(pat, r"\g<1>99999999", html)
    if n > 0:
        html = new_html
        changes.append("強制確定タイムアウト定数を無効化")

# 「経過時間 > 1500〜10000ms で強制記録」のようなインライン比較を検出して無効化
def disable_inline_force(m):
    prefix, ms_str = m.group(1), m.group(2)
    ms = int(ms_str)
    if 1000 <= ms <= 15000:
        changes.append(f"時間経過の強制確定条件({ms}ms)を無効化")
        return f"{prefix}99999999"
    return m.group(0)

html = re.sub(
    r"((?:pendingStart|candidateStart|unstableSince|changeStartTime|firstDiffTime|diffStartTime)\s*(?:>|>=)\s*)(\d{4,5})",
    disable_inline_force,
    html
)
html = re.sub(
    r"(Date\.now\(\)\s*-\s*(?:pendingStart|candidateStart|unstableSince|changeStartTime|firstDiffTime|diffStartTime)\s*(?:>|>=)\s*)(\d{4,5})",
    disable_inline_force,
    html
)

# 5. 序盤の早指しに対応するため、連続記録ロックを 0.5秒 (500ms) + 3回連続一致 + 同一手番連続禁止 に設定
if "window.__lastMoveCnt" in html:
    html = re.sub(r"window\.__lastMoveCnt\s*<\s*\d+", "window.__lastMoveCnt < 3", html)
    html = re.sub(r"window\.__lastRecordedAt\s*\|\|\s*0\)\s*<\s*\d+", "window.__lastRecordedAt || 0) < 500", html)
    changes.append("3回連続一致＋0.5秒ロックに調整")
else:
    m_push = re.search(r"([ \t]*)((?:kifu|moves|moveHistory|gameHistory)\.push\s*\(([^;\n]+)\)\s*;)", html)
    if m_push:
        indent = m_push.group(1)
        push_stmt = m_push.group(2)
        arg_expr = m_push.group(3)
        guard = (
            f"{indent}const __mvObj = ({arg_expr});\n"
            f"{indent}const __sig = JSON.stringify(__mvObj);\n"
            f"{indent}const __turnMark = (typeof __mvObj === 'string' ? __mvObj : (__mvObj && (__mvObj.text || __mvObj.move || __mvObj.kifu || ''))).trim().charAt(0);\n"
            f"{indent}if ((__turnMark === '▲' || __turnMark === '△') && window.__lastTurnMark === __turnMark) return;\n"
            f"{indent}window.__lastMoveCnt = (window.__prevMoveSig === __sig) ? (window.__lastMoveCnt || 0) + 1 : 1;\n"
            f"{indent}window.__prevMoveSig = __sig;\n"
            f"{indent}if (window.__lastMoveCnt < 3) return;\n"
            f"{indent}if (Date.now() - (window.__lastRecordedAt || 0) < 500) return;\n"
            f"{indent}window.__lastMoveCnt = 0;\n"
            f"{indent}window.__lastRecordedAt = Date.now();\n"
            f"{indent}if (__turnMark === '▲' || __turnMark === '△') window.__lastTurnMark = __turnMark;\n"
            f"{indent}{push_stmt}"
        )
        candidate_html = html.replace(m_push.group(0), guard, 1)
        scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", candidate_html, flags=re.S)
        if scripts:
            with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as tf:
                tf.write("\n;\n".join(scripts))
                tf.flush()
                res = subprocess.run(["node", "--check", tf.name], capture_output=True)
                if res.returncode == 0:
                    html = candidate_html
                    changes.append("3回連続一致＋0.5秒ロック＋同一手番連続禁止を追加")

ver = int(time.time())
short_v = ver % 10000
html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", html)
html = re.sub(r"\(12/11 12:00版\+[^)]+\)", f"(12/11 12:00版+早指し対応 v{short_v})", html)
open("index.html", "w", encoding="utf-8").write(html)

if os.path.exists("sw.js"):
    sw = open("sw.js", encoding="utf-8").read()
    sw = re.sub(r'CACHE_NAME = "[^"]+"', f'CACHE_NAME = "shogi-fast-v{ver}"', sw)
    sw = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", sw)
    open("sw.js", "w", encoding="utf-8").write(sw)

print("✅ 修正完了:", " / ".join(dict.fromkeys(changes)) if changes else "キャッシュ更新")
