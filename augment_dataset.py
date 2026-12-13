import os
import random
import numpy as np
import cv2
from PIL import Image, ImageEnhance

DATASET_DIR = "dataset"
TARGET_PER_CLASS = 150  # 各クラスの目標枚数

def augment_image(img):
    # 1. 微小回転 (±8度)
    angle = random.uniform(-8, 8)
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
    img = cv2.warpAffine(img, M, (w, h), borderMode=cv2.BORDER_REPLICATE)

    # 2. 明るさ・コントラストのランダム変更
    pil_img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    
    # 明るさ (0.6 ~ 1.4)
    enhancer = ImageEnhance.Brightness(pil_img)
    pil_img = enhancer.enhance(random.uniform(0.6, 1.4))
    
    # コントラスト (0.7 ~ 1.3)
    enhancer = ImageEnhance.Contrast(pil_img)
    pil_img = enhancer.enhance(random.uniform(0.7, 1.3))

    img = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)

    # 3. わずかなガウシアンノイズ
    if random.random() > 0.5:
        noise = np.random.normal(0, random.uniform(3, 10), img.shape).astype(np.uint8)
        img = cv2.add(img, noise)

    return img

def main():
    if not os.path.exists(DATASET_DIR):
        print(f"エラー: '{DATASET_DIR}' フォルダが見つかりません。")
        return

    print("=== データ自動増幅 (Data Augmentation) 開始 ===")
    
    for class_name in os.listdir(DATASET_DIR):
        class_dir = os.path.join(DATASET_DIR, class_name)
        if not os.path.isdir(class_dir):
            continue

        existing_files = [f for f in os.listdir(class_dir) if f.endswith(('.jpg', '.png', '.jpeg'))]
        num_existing = len(existing_files)
        
        if num_existing == 0:
            continue

        print(f"・ {class_name:<10}: 現在 {num_existing} 枚 ➔ {TARGET_PER_CLASS} 枚へ増幅中...")
        
        # 目標枚数に達するまで生成
        generated_count = 0
        while (num_existing + generated_count) < TARGET_PER_CLASS:
            src_file = random.choice(existing_files)
            src_path = os.path.join(class_dir, src_file)
            
            img = cv2.imread(src_path)
            if img is None:
                continue

            aug_img = augment_image(img)
            save_name = f"aug_{generated_count + 1:04d}_{src_file}"
            cv2.imwrite(os.path.join(class_dir, save_name), aug_img)
            generated_count += 1

    print("\n水増し完了！`python check_dataset.py` で枚数を確認してください。")

if __name__ == "__main__":
    main()