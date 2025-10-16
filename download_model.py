import os
import gdown

MODEL_DIR = "ai_model"
MODEL_PATH = os.path.join(MODEL_DIR, "bert_emotion_model.pth")

# モデル保存用フォルダ作成
os.makedirs(MODEL_DIR, exist_ok=True)

# Google Drive ファイルID
file_id = "1DFCgPpQpZddHdzRWFu2gdFPR3I9J2KyF"
url = f"https://drive.google.com/uc?id={file_id}"

# ダウンロード
gdown.download(url, MODEL_PATH, quiet=False)
print(f"✅ Model downloaded to {MODEL_PATH}")
