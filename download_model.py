# download_model.py
import os
import gdown

file_id = "1DFCgPpQpZddHdzRWFu2gdFPR3I9J2KyF"
output_path = "bert_emotion_model.pth"

# gdownで正しいバイナリをダウンロード
url = f"https://drive.google.com/uc?id={file_id}"
gdown.download(url, output_path, quiet=False)

# 確認用
print(f"Model saved to: {output_path}, size: {os.path.getsize(output_path)/1024/1024:.2f} MB")
