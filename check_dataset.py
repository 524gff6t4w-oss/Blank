import os

target_dir = "dataset"
if not os.path.exists(target_dir):
    for fallback in ["cells", "data"]:
        if os.path.exists(fallback):
            target_dir = fallback
            break

print(f"=== データセット確認: {target_dir} ===")
if os.path.exists(target_dir):
    for root, dirs, files in os.walk(target_dir):
        if root == target_dir:
            continue
        class_name = os.path.basename(root)
        img_files = [f for f in files if f.endswith(('.jpg', '.png', '.jpeg'))]
        print(f"・ {class_name:<10}: {len(img_files)} 枚")
else:
    print("データフォルダが見つかりません。")