import subprocess, os

print("=== 1. shogi_model.onnx の履歴とサイズ ===")
log = subprocess.check_output(
    ["git", "log", "-n", "8", "--pretty=format:%h %s", "--", "shogi_model.onnx"],
    text=True
).strip().splitlines()

for line in log:
    sha, msg = line.split(" ", 1)
    size_out = subprocess.check_output(["git", "cat-file", "-s", f"{sha}:shogi_model.onnx"], text=True).strip()
    mb = int(size_out) / 1024 / 1024
    print(f"  {sha} | {mb:6.2f} MB | {msg}")

print("\n=== 2. index.html の直近の変更履歴 ===")
hlog = subprocess.check_output(
    ["git", "log", "-n", "6", "--pretty=format:%h %s", "--", "index.html"],
    text=True
).strip()
print(hlog)

print("\n=== 3. 現在のモデルファイル一覧 ===")
for f in sorted(os.listdir(".")):
    if f.endswith((".pth", ".pt", ".onnx")):
        print(f"  {f}: {os.path.getsize(f)/1024/1024:.2f} MB")
