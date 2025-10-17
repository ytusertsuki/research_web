# download_model.py
import os
import gdown

def ensure_model_exists(model_path="bert_emotion_model.pth"):
    """モデルファイルが存在しない場合のみGoogle Driveからダウンロードする"""
    if os.path.exists(model_path):
        print(f"✅ モデルファイルは既に存在します: {model_path}")
        return model_path

    print("📥 モデルをGoogle Driveからダウンロード中...")

    # Google Driveの共有リンクID
    file_id = "1DFCgPpQpZddHdzRWFu2gdFPR3I9J2KyF"
    url = f"https://drive.google.com/uc?id={file_id}"

    gdown.download(url, model_path, quiet=False)

    if not os.path.exists(model_path):
        raise FileNotFoundError("❌ モデルのダウンロードに失敗しました。URLまたはIDを確認してください。")

    size = os.path.getsize(model_path) / (1024 * 1024)
    print(f"✅ モデルダウンロード完了 ({size:.2f} MB): {model_path}")
    return model_path
