# download_model.py
import os
import gdown

MODEL_DIR = "ai_model"
os.makedirs(MODEL_DIR, exist_ok=True)

# Google Drive ファイルID
file_id = "1DFCgPpQpZddHdzRWFu2gdFPR3I9J2KyF"
output_path = os.path.join(MODEL_DIR, "bert_emotion_model.pth")

# gdownで正しいバイナリをダウンロード
url = f"https://drive.google.com/uc?id={file_id}"
gdown.download(url, output_path, quiet=False)

# 確認用
print(f"Model saved to: {output_path}, size: {os.path.getsize(output_path)/1024/1024:.2f} MB")
