import os, re, subprocess, tempfile, time

if not os.path.exists("clock.html"):
    raise SystemExit("clock.html が見つかりません")

html = open("clock.html", encoding="utf-8").read()

space_handler = """
    /* スペースキーで対局開始・手番交代（長押し連打・ボタン誤爆防止付き） */
    document.addEventListener('keydown', (e) => {
        if (e.code !== 'Space' && e.key !== ' ') return;
        if (!clockScreen.classList.contains('active')) return;
        const qrModal = document.getElementById('qr-modal');
        if (qrModal && qrModal.classList.contains('active')) return;

        e.preventDefault();
        if (e.repeat) return;

        if (document.activeElement && typeof document.activeElement.blur === 'function') {
            document.activeElement.blur();
        }

        if (gameState === 'ready') {
            handleAreaClick('bottom');
        } else if (gameState === 'playing') {
            switchTurn(activePlayer);
        }
    });
"""

if "e.code !== 'Space'" not in html:
    html = html.replace("</script>\n</body>", space_handler + "\n</script>\n</body>", 1)

scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, flags=re.S)
with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8") as tf:
    tf.write("\n;\n".join(scripts))
    tf.flush()
    res = subprocess.run(["node", "--check", tf.name], capture_output=True, text=True)
    if res.returncode != 0:
        print("❌ JS構文エラー:", res.stderr)
        raise SystemExit(1)

open("clock.html", "w", encoding="utf-8").write(html)

if os.path.exists("sw.js"):
    ver = int(time.time())
    sw = open("sw.js", encoding="utf-8").read()
    sw = re.sub(r'CACHE_NAME = "[^"]+"', f'CACHE_NAME = "shogi-fast-v{ver}"', sw)
    open("sw.js", "w", encoding="utf-8").write(sw)

print("✅ clock.html にスペースキー手番交代を追加しました！")
