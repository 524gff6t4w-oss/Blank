import re, shutil, time

with open("index.html", "r", encoding="utf-8") as f:
    html = f.read()

ver = int(time.time())

if "const topCells = diffs.slice(0, 6);" in html:
    print("✅ 高速化コード（上位6マス限定）はすでに適用済みです")
else:
    pattern = re.compile(
        r"([ \t]*)cachedTensorRgba\s*=\s*new\s+Uint8ClampedArray\(warpedRgba\);\s*"
        r"const\s+inputTensor\s*=\s*new\s+ort\.Tensor\(\"float32\",\s*cachedTensorData,\s*\[81,\s*3,\s*128,\s*128\]\);\s*"
        r"const\s+results\s*=\s*await\s+session\.run\(\{\s*input:\s*inputTensor\s*\}\);\s*"
        r"const\s+flatRows\s*=\s*logitsToGridRows\(results\.output\.data,\s*numClasses,\s*81\);\s*"
        r"const\s+grid\s*=\s*\[\];\s*"
        r"for\s*\(let\s+rIdx\s*=\s*0;\s*rIdx\s*<\s*9;\s*rIdx\+\+\)\s*\{\s*"
        r"grid\.push\(flatRows\.slice\(rIdx\s*\*\s*9,\s*\(rIdx\s*\+\s*1\)\s*\*\s*9\)\);\s*"
        r"\}\s*"
        r"cachedGridProbs\s*=\s*grid;\s*"
        r"cachedInferRgba\s*=\s*new\s+Uint8ClampedArray\(warpedRgba\);\s*"
        r"lastAiMs\s*=\s*performance\.now\(\)\s*-\s*t0;\s*"
        r"return\s+grid;"
    )
    replacement = r"""\1const prevRgbaForDiff = cachedTensorRgba;
\1const prevGridForDiff = cachedGridProbs;
\1cachedTensorRgba = new Uint8ClampedArray(warpedRgba);
\1const CELL_FLOATS = 3 * 128 * 128;
\1let grid;
\1if (prevRgbaForDiff && prevGridForDiff && prevRgbaForDiff.length === warpedRgba.length) {
\1  const side = Math.round(Math.sqrt(warpedRgba.length / 4));
\1  const cellPx = Math.floor(side / 9);
\1  const pad = Math.floor(cellPx * 0.15);
\1  const diffs = [];
\1  for (let idx = 0; idx < 81; idx++) {
\1    const r = Math.floor(idx / 9);
\1    const c = idx % 9;
\1    const x0 = c * cellPx + pad;
\1    const y0 = r * cellPx + pad;
\1    const x1 = (c + 1) * cellPx - pad;
\1    const y1 = (r + 1) * cellPx - pad;
\1    let sum = 0, cnt = 0;
\1    for (let y = y0; y < y1; y += 4) {
\1      const rowOff = y * side * 4;
\1      for (let x = x0; x < x1; x += 4) {
\1        const p = rowOff + x * 4;
\1        sum += Math.abs(warpedRgba[p] - prevRgbaForDiff[p])
\1             + Math.abs(warpedRgba[p + 1] - prevRgbaForDiff[p + 1])
\1             + Math.abs(warpedRgba[p + 2] - prevRgbaForDiff[p + 2]);
\1        cnt += 3;
\1      }
\1    }
\1    const meanDiff = cnt > 0 ? sum / cnt : 0;
\1    if (meanDiff > 2.5) diffs.push({ idx, meanDiff });
\1  }
\1  if (diffs.length === 0) {
\1    cachedInferRgba = new Uint8ClampedArray(warpedRgba);
\1    lastAiMs = performance.now() - t0;
\1    return prevGridForDiff;
\1  }
\1  diffs.sort((a, b) => b.meanDiff - a.meanDiff);
\1  const topCells = diffs.slice(0, 6);
\1  const subData = new Float32Array(topCells.length * CELL_FLOATS);
\1  for (let k = 0; k < topCells.length; k++) {
\1    const off = topCells[k].idx * CELL_FLOATS;
\1    subData.set(cachedTensorData.subarray(off, off + CELL_FLOATS), k * CELL_FLOATS);
\1  }
\1  const subTensor = new ort.Tensor("float32", subData, [topCells.length, 3, 128, 128]);
\1  const results = await session.run({ input: subTensor });
\1  const subRows = logitsToGridRows(results.output.data, numClasses, topCells.length);
\1  grid = prevGridForDiff.map(row => row.slice());
\1  for (let k = 0; k < topCells.length; k++) {
\1    const cIdx = topCells[k].idx;
\1    grid[Math.floor(cIdx / 9)][cIdx % 9] = subRows[k];
\1  }
\1} else {
\1  const inputTensor = new ort.Tensor("float32", cachedTensorData, [81, 3, 128, 128]);
\1  const results = await session.run({ input: inputTensor });
\1  const flatRows = logitsToGridRows(results.output.data, numClasses, 81);
\1  grid = [];
\1  for (let rIdx = 0; rIdx < 9; rIdx++) {
\1    grid.push(flatRows.slice(rIdx * 9, (rIdx + 1) * 9));
\1  }
\1}
\1cachedGridProbs = grid;
\1cachedInferRgba = new Uint8ClampedArray(warpedRgba);
\1lastAiMs = performance.now() - t0;
\1return grid;"""

    new_html, n = pattern.subn(replacement, html, count=1)
    if n == 1:
        shutil.copy2("index.html", "index.html.bak_fast")
        html = new_html
        print("✅ 高速化コード（上位6マス限定）を index.html に適用しました")
    else:
        print("❌ 対象箇所が見つかりませんでした")
        raise SystemExit(1)

html = re.sub(r"shogi_model\.onnx(?:\?v=\d+)?", f"shogi_model.onnx?v={ver}", html)
with open("index.html", "w", encoding="utf-8") as f:
    f.write(html)

try:
    with open("sw.js", "r", encoding="utf-8") as f:
        sw = f.read()
    sw = re.sub(r'CACHE_NAME\s*=\s*"[^"]+"', f'CACHE_NAME = "shogi-ai-recorder-v{ver}"', sw)
    with open("sw.js", "w", encoding="utf-8") as f:
        f.write(sw)
    print(f"✅ sw.js キャッシュ名を shogi-ai-recorder-v{ver} に更新しました")
except FileNotFoundError:
    pass
