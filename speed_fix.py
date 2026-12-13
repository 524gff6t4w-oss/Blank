import re, shutil, time

with open("index.html", "r", encoding="utf-8") as f:
    html = f.read()

pos = html.find("function predictBoardProbs")
if pos == -1:
    print("❌ predictBoardProbs が見つかりませんでした")
    raise SystemExit(1)

brace_start = html.find("{", pos)
depth = 0
end_pos = brace_start
for i in range(brace_start, len(html)):
    if html[i] == "{":
        depth += 1
    elif html[i] == "}":
        depth -= 1
        if depth == 0:
            end_pos = i + 1
            break

fn_code = html[pos:end_pos]
print("=== predictBoardProbs の中身 ===")
print(fn_code)

m_loop = re.search(
    r"for\s*\(\s*(?:const|let|var)\s+(\w+)\s+of\s+(\w+)\s*\)\s*\{[\s\S]*?session\.run",
    fn_code,
)
m_diff = re.search(r"\b(rawDiffs|cellDiffs|diffs)\b", fn_code)

if m_loop and m_diff and m_loop.group(2) not in ("allIndices", "indices81"):
    list_var = m_loop.group(2)
    diff_var = m_diff.group(1)
    insert_pos = m_loop.start()
    cap_snippet = (
        f"if ({list_var}.length > 6 && typeof {diff_var} !== 'undefined') {{\n"
        f"    {list_var}.sort((a, b) => ({diff_var}[b] || 0) - ({diff_var}[a] || 0));\n"
        f"    {list_var}.length = 6;\n"
        f"  }}\n  "
    )
    new_fn = fn_code[:insert_pos] + cap_snippet + fn_code[insert_pos:]
    new_html = html[:pos] + new_fn + html[end_pos:]
    shutil.copy2("index.html", "index.html.bak_before_speedfix")
    ver = int(time.time())
    new_html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", new_html)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(new_html)
    print(f"\n✅ 自動最適化完了: {list_var} を変化量上位6マスに制限しました！")
else:
    print("\nℹ️ 自動書き換えはスキップしました（上のコード画面のスクショを送ってください）")
